`timescale 1ns/1ps
// Testbench for the cyclic 001011 sequence generator.
// Timing per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    wire data_ref, data_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({data_ref} !== {data_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b ref=%b dut=%b", $time, rst_n, data_ref, data_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    integer i;
    initial begin
        rst_n = 1'b0;
        @(posedge clk); #3;          // first edge with reset low
        chk_en = 1'b1;
        step(2);
        rst_n = 1'b1;                // release between edges
        step(40);                    // several full periods
        // asynchronous reset in the middle of a cycle (data must clear at once)
        rst_n = 1'b0; step(1);
        rst_n = 1'b1; step(13);
        // reset at various phases of the sequence
        for (i = 0; i < 8; i = i + 1) begin
            step(i + 1);
            rst_n = 1'b0; #1;        // not aligned to a clock edge
            step(1 + (i % 3));
            rst_n = 1'b1;
            step(9);
        end
        // very short reset pulse without a clock edge inside it
        step(3);
        rst_n = 1'b0; #1; rst_n = 1'b1;
        step(14);
        // long run
        step(200);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
