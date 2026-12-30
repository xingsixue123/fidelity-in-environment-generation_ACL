`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,a; wire match_r,match_d;
    wire all_r=match_r, all_d=match_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.match(match_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.match(match_d));
    integer errors=0,samples=0,i;
    reg [8:0] pat1=9'b011000110, pat2=9'b011101110;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b a=%b ref=%b dut=%b",$time,rst_n,a,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;a=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=8;i>=0;i=i-1) begin @(negedge clk); a=pat1[i]; end
        repeat(5) @(negedge clk);
        for(i=8;i>=0;i=i-1) begin @(negedge clk); a=pat2[i]; end
        repeat(5) @(negedge clk);
        for(i=0;i<4000;i=i+1) begin @(negedge clk); a=$urandom; if(i%700==0) rst_n=($urandom%5==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
