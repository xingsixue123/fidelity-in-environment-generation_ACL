`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; wire [3:0] gray_r,gray_d;
    wire [3:0] all_r=gray_r, all_d=gray_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.gray_out(gray_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.gray_out(gray_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b ref=%b dut=%b",$time,rst_n,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(80) @(negedge clk);
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(80) @(negedge clk);
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
