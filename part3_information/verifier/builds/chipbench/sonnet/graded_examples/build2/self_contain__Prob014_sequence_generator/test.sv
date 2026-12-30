`timescale 1ns/1ps
// Testbench skeleton: inputs change 1ns after a clock edge, outputs of RefModule and TopModule are compared
// (with !==, so X/Z never match a known value) 4ns after the posedge (before negedge) and 9ns after (before the next posedge).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n;
    wire data_ref, data_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (data_ref !== data_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d data ref=%b dut=%b", $time, tag, data_ref, data_dut);
            end
        end
    endtask

    // sampling process: twice per clock period
    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    integer i;
    initial begin
        rst_n = 0;
        cyc(3); #1 rst_n = 1;            // release shortly after a posedge
        cyc(20);
        // mid-run reset asserted asynchronously between clock edges (restart sequence)
        @(negedge clk); #2 rst_n = 0;  #1;
        @(negedge clk); #1 ;
        @(posedge clk); #1 rst_n = 1;
        cyc(15);
        // glitch-free short reset pulse not touching any clock edge
        @(posedge clk); #6 rst_n = 0; #2 rst_n = 1;
        cyc(15);
        for (i = 0; i < 200; i = i + 1) begin
            @(posedge clk); #1;
            rst_n = ($urandom % 23 != 0);
        end
        rst_n = 1; cyc(20);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
