`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n;
    wire [3:0] gray_r, gray_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.gray_out(gray_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.gray_out(gray_d));
    task check; begin
        samples=samples+1;
        if(gray_d!==gray_r) begin
            if(errors<5) $display("MISMATCH at %0t: ref=%b dut=%b",$time,gray_r,gray_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<200;i=i+1) @(negedge clk);
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
