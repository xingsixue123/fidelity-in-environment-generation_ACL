`timescale 1ps/1ps

module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end 

always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end 

endmodule  

module tb;
    reg        wclk;
    reg        rclk;
    reg        wrstn;
    reg        rrstn;
    reg        winc;
    reg        rinc;
    reg  [7:0] wdata;

    wire       wfull_ref;
    wire       rempty_ref;
    wire [7:0] rdata_ref;

    wire       wfull_dut;
    wire       rempty_dut;
    wire [7:0] rdata_dut;

    integer total_samples;
    integer mismatches;
    integer i;
    reg        checking_en;
    reg        concurrent_en;
    reg [31:0] wlfsr;
    reg [31:0] rlfsr;
    reg [7:0]  wcnt;

    RefModule u_ref (
        .wclk   (wclk),
        .rclk   (rclk),
        .wrstn  (wrstn),
        .rrstn  (rrstn),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_ref),
        .rempty (rempty_ref),
        .rdata  (rdata_ref)
    );

    TopModule u_dut (
        .wclk   (wclk),
        .rclk   (rclk),
        .wrstn  (wrstn),
        .rrstn  (rrstn),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_dut),
        .rempty (rempty_dut),
        .rdata  (rdata_dut)
    );

    // Non-colliding asynchronous clocks:
    // wclk: period 40 -> posedges at 20 + 40k (4 mod 8), negedges at 40 + 40k (0 mod 8)
    // rclk: period 64 -> posedges at 32 + 64m (0 mod 8), negedges at 64 + 64m (0 mod 8)
    // Minimum separation between any posedge wclk and posedge rclk is 4ps.
    initial begin
        wclk = 1'b0;
        forever #20 wclk = ~wclk;
    end

    initial begin
        rclk = 1'b0;
        forever #32 rclk = ~rclk;
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end

    task automatic check;
        reg err;
        begin
            total_samples = total_samples + 1;
            err = 1'b0;
            if (wfull_ref  !== (wfull_ref  ^ wfull_dut  ^ wfull_ref))  err = 1'b1;
            if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) err = 1'b1;
            if (rdata_ref  !== (rdata_ref  ^ rdata_dut  ^ rdata_ref))  err = 1'b1;
            if (err) begin
                if (mismatches < 25)
                    $display("Mismatch at %0t: wrstn=%b rrstn=%b winc=%b rinc=%b wdata=%h | ref={full=%b empty=%b rdata=%h} dut={full=%b empty=%b rdata=%h}",
                             $time, wrstn, rrstn, winc, rinc, wdata,
                             wfull_ref, rempty_ref, rdata_ref,
                             wfull_dut, rempty_dut, rdata_dut);
                mismatches = mismatches + 1;
            end
        end
    endtask

    // Check #1 after every posedge wclk (5 mod 8) and #1 after every posedge rclk (1 mod 8)
    always @(posedge wclk) begin
        #1;
        if (checking_en)
            check();
    end

    always @(posedge rclk) begin
        #1;
        if (checking_en)
            check();
    end

    function [31:0] next_lfsr(input [31:0] s);
        begin
            next_lfsr = {s[30:0], s[31] ^ s[21] ^ s[1] ^ s[0]};
        end
    endfunction

    // Independent read-domain driver during concurrent phase
    always @(negedge rclk) begin
        if (concurrent_en) begin
            #2;
            rlfsr = next_lfsr(rlfsr);
            rinc  = rlfsr[0] | rlfsr[3];
        end
    end

    initial begin
        total_samples = 0;
        mismatches    = 0;
        checking_en   = 1'b0;
        concurrent_en = 1'b0;
        wlfsr         = 32'hDEAD_BEEF;
        rlfsr         = 32'hCAFE_BABE;
        wcnt          = 8'h00;

        wrstn = 1'b0;
        rrstn = 1'b0;
        winc  = 1'b0;
        rinc  = 1'b0;
        wdata = 8'h00;

        // Check async reset before first clock edges
        #2;
        check();
        checking_en = 1'b1;

        // Hold both domains in reset for several cycles
        repeat (3) @(posedge rclk);

        // Release resets safely at negedge + #2 (2 mod 8)
        @(negedge wclk); #2; wrstn = 1'b1;
        @(negedge rclk); #2; rrstn = 1'b1;

        repeat (3) @(posedge rclk);

        // ------------------------------------------------------------------
        // Phase 1: Single write -> exact 1 wclk + 2 rclk crossing latency -> read + underflow
        // ------------------------------------------------------------------
        @(negedge wclk); #2;
        winc  = 1'b1;
        wdata = 8'hA5;
        @(posedge wclk); // W0: writes RAM[0], waddr_bin 0->1
        @(negedge wclk); #2;
        winc  = 1'b0;
        wdata = 8'h00;

        // Wait 1 wclk (W1: waddr_gray_reg updates) + 2 rclk (R1, R2: wptr_r2 updates -> rempty=0)
        @(posedge wclk);
        repeat (2) @(posedge rclk);
        #1;
        // Now read the single byte
        @(negedge rclk); #2;
        rinc = 1'b1;
        @(posedge rclk); // Reads 8'hA5, rempty immediately goes 1
        // Attempt 3 underflow reads while rempty==1
        repeat (3) @(posedge rclk);
        @(negedge rclk); #2;
        rinc = 1'b0;

        // Wait for rptr to sync back to write domain
        repeat (2) @(posedge rclk);
        repeat (3) @(posedge wclk);

        // ------------------------------------------------------------------
        // Phase 2: Fill to FULL (16 writes) + 4 overflow attempts + 1 read -> exact 1 rclk + 2 wclk latency
        // ------------------------------------------------------------------
        for (i = 0; i < 16; i = i + 1) begin
            @(negedge wclk); #2;
            winc  = 1'b1;
            wdata = 8'h10 + i[7:0];
            @(posedge wclk);
        end
        // Attempt 4 overflow writes while wfull==1
        for (i = 0; i < 4; i = i + 1) begin
            @(negedge wclk); #2;
            winc  = 1'b1;
            wdata = 8'hE0 + i[7:0];
            @(posedge wclk);
        end
        @(negedge wclk); #2;
        winc  = 1'b0;
        wdata = 8'h00;

        // Wait for wptr to sync to read domain
        repeat (2) @(posedge wclk);
        repeat (3) @(posedge rclk);

        // Read 1 entry -> 1 rclk + 2 wclk later wfull must deassert
        @(negedge rclk); #2;
        rinc = 1'b1;
        @(posedge rclk); // R0: reads 8'h10
        @(negedge rclk); #2;
        rinc = 1'b0;
        @(posedge rclk); // R1: raddr_gray_reg updates
        repeat (2) @(posedge wclk); // W1, W2: rptr_w2 updates -> wfull=0

        // Write 1 entry -> wfull immediately asserts again
        @(negedge wclk); #2;
        winc  = 1'b1;
        wdata = 8'h99;
        @(posedge wclk);
        @(negedge wclk); #2;
        winc  = 1'b0;

        // Wait for sync, then drain all 16 entries + 4 underflow attempts
        repeat (2) @(posedge wclk);
        repeat (3) @(posedge rclk);

        @(negedge rclk); #2;
        rinc = 1'b1;
        repeat (20) @(posedge rclk);
        @(negedge rclk); #2;
        rinc = 1'b0;

        repeat (2) @(posedge rclk);
        repeat (3) @(posedge wclk);

        // ------------------------------------------------------------------
        // Phase 3: Concurrent read & write across multiple pointer wrap-arounds (> 48 entries)
        // ------------------------------------------------------------------
        concurrent_en = 1'b1;
        for (i = 0; i < 240; i = i + 1) begin
            @(negedge wclk); #2;
            wlfsr = next_lfsr(wlfsr);
            // Alternate busy and quiet write phases so FIFO exercises both wfull and rempty
            if ((i % 40) < 25)
                winc = wlfsr[0] | wlfsr[2];
            else
                winc = 1'b0;
            wcnt  = wcnt + 8'd1;
            wdata = wcnt ^ wlfsr[15:8];
        end
        @(negedge wclk); #2;
        winc = 1'b0;
        concurrent_en = 1'b0;

        // Drain whatever remains
        @(negedge rclk); #2;
        rinc = 1'b1;
        repeat (22) @(posedge rclk);
        @(negedge rclk); #2;
        rinc = 1'b0;

        // ------------------------------------------------------------------
        // Phase 4: Mid-operation async reset of both domains + post-reset integrity
        // ------------------------------------------------------------------
        for (i = 0; i < 7; i = i + 1) begin
            @(negedge wclk); #2;
            winc  = 1'b1;
            wdata = 8'hC0 + i[7:0];
            @(posedge wclk);
        end
        @(negedge wclk); #2;
        winc = 1'b0;
        repeat (2) @(posedge wclk);
        repeat (3) @(posedge rclk);

        // Assert async resets mid-cycle (at 2 mod 8) and check #1 later (3 mod 8)
        @(negedge wclk); #2;
        wrstn = 1'b0;
        rrstn = 1'b0;
        #1;
        check();

        repeat (3) @(posedge rclk);

        @(negedge wclk); #2; wrstn = 1'b1;
        @(negedge rclk); #2; rrstn = 1'b1;
        repeat (2) @(posedge rclk);

        // Post-reset write & read back 4 entries
        for (i = 0; i < 4; i = i + 1) begin
            @(negedge wclk); #2;
            winc  = 1'b1;
            wdata = 8'hD0 + i[7:0];
            @(posedge wclk);
        end
        @(negedge wclk); #2;
        winc = 1'b0;
        repeat (2) @(posedge wclk);
        repeat (3) @(posedge rclk);

        @(negedge rclk); #2;
        rinc = 1'b1;
        repeat (6) @(posedge rclk);
        @(negedge rclk); #2;
        rinc = 1'b0;

        repeat (2) @(posedge rclk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", mismatches, total_samples);
    end
endmodule
