`timescale 1 ps/1 ps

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

module tb();
    // Non-overlapping clocks: wclk edges on EVEN times (period 12: 6,12,18,24...),
    // rclk edges on ODD times (starts at #3, period 16: 11,19,27,35...)
    logic       wclk = 0;
    logic       rclk = 0;
    logic       wrstn;
    logic       rrstn;
    logic       winc;
    logic       rinc;
    logic [7:0] wdata;

    logic       wfull_ref,  wfull_dut;
    logic       rempty_ref, rempty_dut;
    logic [7:0] rdata_ref,  rdata_dut;

    always #6 wclk = ~wclk;

    initial begin
        #3;
        forever #8 rclk = ~rclk;
    end

    RefModule good1 (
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

    TopModule top_module1 (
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

    wire wfull_ok  = (wfull_ref  === (wfull_ref  ^ wfull_dut  ^ wfull_ref));
    wire rempty_ok = (rempty_ref === (rempty_ref ^ rempty_dut ^ rempty_ref));
    wire rdata_ok  = (rdata_ref  === (rdata_ref  ^ rdata_dut  ^ rdata_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    // Sample write domain outputs 2ps after wclk posedge (no rclk edge within +-1ps since rclk is odd and wclk+2 is even)
    always @(posedge wclk) begin
        #2;
        if (check_en) begin
            samples++;
            if (!wfull_ok) begin
                if (errors < 10)
                    $display("Mismatch (wclk) at time %0t: wfull ref=%b dut=%b", $time, wfull_ref, wfull_dut);
                errors++;
            end
        end
    end

    // Sample read domain outputs 2ps after rclk posedge (odd + 2 = odd, never hits even wclk)
    always @(posedge rclk) begin
        #2;
        if (check_en) begin
            samples++;
            if (!(rempty_ok && rdata_ok)) begin
                if (errors < 10)
                    $display("Mismatch (rclk) at time %0t: rempty ref=%b dut=%b rdata ref=%h dut=%h",
                             $time, rempty_ref, rempty_dut, rdata_ref, rdata_dut);
                errors++;
            end
        end
    end

    // Write-side driver
    initial begin
        wrstn = 1'b1;
        rrstn = 1'b1;
        winc  = 1'b0;
        rinc  = 1'b0;
        wdata = 8'd0;
        #1;
        wrstn = 1'b0;
        rrstn = 1'b0;
        #2;
        // Verify async reset immediately sets wfull=0, rempty=1 before any clock edge
        samples++;
        if (!(wfull_ok && rempty_ok)) begin
            $display("Async reset mismatch at time %0t: wfull ref=%b dut=%b rempty ref=%b dut=%b",
                     $time, wfull_ref, wfull_dut, rempty_ref, rempty_dut);
            errors++;
        end
        check_en = 1'b1;

        repeat (2) @(posedge rclk);
        @(negedge rclk);
        #1;
        wrstn = 1'b1;
        rrstn = 1'b1;

        // Phase 1: Try reading while empty (must not advance pointer)
        @(posedge rclk); rinc <= 1'b1;
        repeat (3) @(posedge rclk);
        rinc <= 1'b0;

        // Phase 2: Write 1 single word and watch exact CDC latency (1 wclk + 2 rclk) until rempty drops
        @(posedge wclk); winc <= 1'b1; wdata <= 8'hA5;
        @(posedge wclk); winc <= 1'b0;
        repeat (8) @(posedge rclk);
        // Read that 1 word and verify rempty immediately goes back high
        @(posedge rclk); rinc <= 1'b1;
        @(posedge rclk); rinc <= 1'b0;
        repeat (6) @(posedge wclk);

        // Phase 3: Fill FIFO completely (16 words + 4 extra attempted writes while full!)
        begin
            int i;
            for (i = 0; i < 20; i++) begin
                @(posedge wclk);
                winc  <= 1'b1;
                wdata <= 8'h10 + i[7:0];
            end
            @(posedge wclk);
            winc <= 1'b0;
        end
        // Wait for CDC to settle
        repeat (6) @(posedge rclk);

        // Read 1 word and watch exact CDC latency (1 rclk + 2 wclk) until wfull drops
        @(posedge rclk); rinc <= 1'b1;
        @(posedge rclk); rinc <= 1'b0;
        repeat (8) @(posedge wclk);

        // Drain remaining 15 words + 4 extra reads while empty
        begin
            int i;
            for (i = 0; i < 19; i++) begin
                @(posedge rclk);
                rinc <= 1'b1;
            end
            @(posedge rclk);
            rinc <= 1'b0;
        end
        repeat (6) @(posedge wclk);

        // Phase 4: Simultaneous concurrent randomized read & write across multiple pointer wrap-arounds
        fork
            begin
                repeat (160) begin
                    @(posedge wclk);
                    winc  <= ($urandom_range(0, 2) != 0); // ~67% write rate
                    wdata <= $urandom_range(0, 255);
                end
                @(posedge wclk);
                winc <= 1'b0;
            end
            begin
                repeat (140) begin
                    @(posedge rclk);
                    rinc <= ($urandom_range(0, 2) != 0); // ~67% read rate
                end
                @(posedge rclk);
                rinc <= 1'b0;
            end
        join

        // Drain whatever remains
        repeat (6) @(posedge rclk);
        repeat (20) begin
            @(posedge rclk);
            rinc <= 1'b1;
        end
        @(posedge rclk);
        rinc <= 1'b0;

        // Phase 5: Mid-run async reset while partially full
        repeat (5) begin
            @(posedge wclk);
            winc  <= 1'b1;
            wdata <= $urandom_range(0, 255);
        end
        @(posedge wclk);
        winc <= 1'b0;
        repeat (5) @(posedge rclk);

        // Assert async resets away from clock edges
        #2;
        wrstn = 1'b0;
        rrstn = 1'b0;
        #2;
        samples++;
        if (!(wfull_ok && rempty_ok)) begin
            $display("Mid-run async reset mismatch at time %0t: wfull ref=%b dut=%b rempty ref=%b dut=%b",
                     $time, wfull_ref, wfull_dut, rempty_ref, rempty_dut);
            errors++;
        end
        repeat (2) @(posedge rclk);
        #2;
        wrstn = 1'b1;
        rrstn = 1'b1;

        // Write and read 20 entries after reset (forces pointer wrap after reset)
        fork
            begin
                int j;
                for (j = 0; j < 24; j++) begin
                    @(posedge wclk);
                    winc  <= 1'b1;
                    wdata <= 8'hC0 + j[7:0];
                end
                @(posedge wclk);
                winc <= 1'b0;
            end
            begin
                repeat (6) @(posedge rclk);
                repeat (26) begin
                    @(posedge rclk);
                    rinc <= 1'b1;
                end
                @(posedge rclk);
                rinc <= 1'b0;
            end
        join

        repeat (4) @(posedge rclk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
