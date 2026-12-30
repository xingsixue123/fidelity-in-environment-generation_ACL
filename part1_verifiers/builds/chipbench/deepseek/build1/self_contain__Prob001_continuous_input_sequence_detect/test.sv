`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,a; wire match_r,match_d;
    wire all_r=match_r, all_d=match_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.match(match_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.match(match_d));
    integer errors=0,samples=0,i;
    reg [7:0] pat = 8'b01110001;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b a=%b ref=%b dut=%b",$time,rst_n,a,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;a=0;
        repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        // explicit pattern, MSB-first into shift
        for(i=7;i>=0;i=i-1) begin @(negedge clk); a=pat[i]; end
        repeat(4) @(negedge clk);
        // inject again
        for(i=7;i>=0;i=i-1) begin @(negedge clk); a=pat[i]; end
        repeat(6) @(negedge clk);
        for(i=0;i<3000;i=i+1) begin @(negedge clk); a=$urandom; if(i%500==0) rst_n=($urandom%4==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
