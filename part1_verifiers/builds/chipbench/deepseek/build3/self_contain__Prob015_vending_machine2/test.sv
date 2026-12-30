`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,d1,d2,sel; wire o11,o21,o31,o12,o22,o32; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(o11),.out2(o21),.out3(o31));
    TopModule d(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(o12),.out2(o22),.out3(o32));
    always @(posedge clk) begin #1; samples=samples+1; if({o11,o21,o31}!=={o12,o22,o32}) begin errors=errors+1; if(errors<5) $display("bad t=%0t sel=%b ref=%b%b%b dut=%b%b%b",$time,sel,o11,o21,o31,o12,o22,o32); end end
    always @(negedge rst) begin #1; samples=samples+1; if({o11,o21,o31}!=={o12,o22,o32}) errors=errors+1; end
    initial begin
        rst=0; d1=0; d2=0; sel=0; repeat(3) @(negedge clk); rst=1;
        @(negedge clk); d1=1; repeat(3) @(negedge clk); d1=0; repeat(2) @(negedge clk);
        @(negedge clk); d2=1; repeat(3) @(negedge clk); d2=0; repeat(2) @(negedge clk);
        @(negedge clk); sel=1; d2=1; repeat(5) @(negedge clk); d2=0; repeat(2) @(negedge clk);
        @(negedge clk); d1=1; d2=1; repeat(6) @(negedge clk); d1=0; d2=0; repeat(2) @(negedge clk);
        for(i=0;i<200;i=i+1) begin @(negedge clk); d1=$urandom; d2=$urandom; sel=$urandom; end
        @(negedge clk); rst=0; repeat(2) @(negedge clk); rst=1; repeat(4) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
