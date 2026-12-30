`timescale 1ns/1ps
// Testbench for the synchronous FIFO (WIDTH=8, DEPTH=16, default parameters).
// Timeline per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
// The reset kind is not stated ("active low reset"): rst_n only changes at stimulus time, is held >= 1 clock edge, and
// sample B in the cycle where reset is asserted is masked.
// rdata is only compared after a read has been accepted since the last reset (before that it is RAM output register content).
// Never applied: winc and rinc together while the FIFO is full (behaviour not pinned down by the prompt).

// RAM provided by the task (the candidate must not define it)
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
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n = 1'b1;
    reg        winc  = 1'b0;
    reg        rinc  = 1'b0;
    reg  [7:0] wdata = 8'd0;
    wire       wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;
    reg     maskB   = 1'b0;
    reg     rd_valid = 1'b0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) rd_valid <= 1'b0;
        else if (rinc && !rempty_r) rd_valid <= 1'b1;
    end

    task automatic check(input only_data);
        reg bad;
        begin
            if (chk_en) begin
                samples = samples + 1;
                bad = 1'b0;
                if (!only_data && ({wfull_r, rempty_r} !== {wfull_d, rempty_d})) bad = 1'b1;
                if (rd_valid && (rdata_r !== rdata_d)) bad = 1'b1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t full ref=%b dut=%b empty ref=%b dut=%b rdata ref=%h dut=%h valid=%b",
                                 $time, wfull_r, wfull_d, rempty_r, rempty_d, rdata_r, rdata_d, rd_valid);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check(1'b0); end
    always @(negedge clk) begin #2; if (maskB) begin maskB = 1'b0; check(1'b1); end else check(1'b0); end

    reg [31:0] seed = 32'hC0FFEE11;
    function [31:0] rnd;
        input integer dummy;
        begin
            seed = seed ^ (seed << 13);
            seed = seed ^ (seed >> 17);
            seed = seed ^ (seed << 5);
            rnd  = seed;
        end
    endfunction

    task automatic tick;
        begin
            @(posedge clk);
            #3;
        end
    endtask

    // one cycle with write probability pw and read probability pr (percent); winc&rinc never together while full
    task automatic cyc(input integer pw, input integer pr);
        begin
            winc  = ((rnd(0) % 100) < pw);
            rinc  = ((rnd(0) % 100) < pr);
            wdata = rnd(0);
            if (wfull_r && winc && rinc) begin
                if (rnd(0) & 1) winc = 1'b0; else rinc = 1'b0;
            end
            tick;
        end
    endtask

    task automatic run(input integer n, input integer pw, input integer pr);
        integer j;
        begin
            for (j = 0; j < n; j = j + 1) cyc(pw, pr);
        end
    endtask

    task automatic do_reset(input integer n, input integer pw, input integer pr);
        integer j;
        begin
            rst_n = 1'b0; maskB = 1'b1;
            for (j = 0; j < n; j = j + 1) begin
                winc = ((rnd(0) % 100) < pw); rinc = ((rnd(0) % 100) < pr); wdata = rnd(0);
                tick;
            end
            rst_n = 1'b1;
        end
    endtask

    integer i, k;
    initial begin
        // ---------------- power-up reset ----------------
        rst_n = 1'b0;
        tick;
        chk_en = 1'b1;
        tick;
        rst_n = 1'b1;
        run(3, 0, 0);
        // reads while empty are ignored
        run(5, 0, 100);
        // single write, immediate read
        winc = 1'b1; rinc = 1'b0; wdata = 8'hA5; tick;
        winc = 1'b0; rinc = 1'b1; tick;
        rinc = 1'b0; tick; tick;
        // simultaneous write and read while empty: write accepted, read ignored
        winc = 1'b1; rinc = 1'b1; wdata = 8'h3C; tick;
        winc = 1'b0; rinc = 1'b0; tick;
        winc = 1'b0; rinc = 1'b1; tick;            // reads 3C
        rinc = 1'b0; run(2, 0, 0);
        // fill (writes continue while full, data keeps changing) then drain (reads continue while empty)
        for (k = 0; k < 3; k = k + 1) begin
            run(40, 100, 0);
            run(6, 100, 0);
            run(40, 0, 100);
            run(5, 0, 100);
        end
        // fill to exactly 15 / 16, partial drains
        run(15, 100, 0); run(2, 0, 0); run(1, 100, 0); run(2, 0, 0);
        run(1, 0, 100); run(2, 0, 0); run(1, 100, 0); run(3, 0, 0);
        run(16, 0, 100);
        // simultaneous read/write at every occupancy level
        for (k = 0; k <= 16; k = k + 1) begin
            run(k, 100, 0);
            run(24, 100, 100);
            run(40, 0, 100);
            run(2, 0, 0);
        end
        // alternate single steps
        for (i = 0; i < 80; i = i + 1) begin
            winc = i[0]; rinc = ~i[0]; wdata = rnd(0); tick;
        end
        winc = 1'b0; rinc = 1'b0; tick;
        // reset at different occupancies / with activity during reset
        run(16, 100, 0);
        do_reset(1, 50, 50);
        run(10, 100, 30);
        run(3, 0, 100);
        do_reset(2, 100, 100);
        run(20, 100, 0);
        run(5, 50, 50);
        do_reset(3, 0, 100);
        run(7, 100, 100);
        run(20, 0, 100);
        run(9, 100, 0);
        do_reset(1, 0, 0);
        run(40, 100, 100);
        // random traffic with different load profiles (pointers wrap many times)
        for (k = 0; k < 12; k = k + 1) begin
            case (k % 6)
                0: run(600, 30, 70);
                1: run(600, 70, 30);
                2: run(600, 50, 50);
                3: run(600, 90, 90);
                4: run(600, 10, 10);
                default: run(600, 80, 60);
            endcase
            if (k % 4 == 3) do_reset(1 + (k % 3), 60, 60);
        end
        winc = 1'b0; rinc = 1'b0;
        run(40, 0, 0);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
