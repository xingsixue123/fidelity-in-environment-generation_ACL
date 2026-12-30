`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,a; wire m1,m2; integer errors=0,samples=0,i;
    reg [0:15] seq;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.match(m1));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.match(m2));
    always @(posedge clk) begin #1; samples=samples+1; if(m1!==m2) begin errors=errors+1; if(errors<5) $display("bad t=%0t a=%b ref=%b dut=%b",$time,a,m1,m2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(m1!==m2) errors=errors+1; end
    initial begin
        rst_n=0; a=0;
        repeat(3) @(negedge clk); rst_n=1;
        seq=16'b0111_0001_1010_0101; a=seq[0];
        for(i=1;i<16;i=i+1) begin @(negedge clk); a=seq[i]; end
        seq=16'b0000_0111_0001_0000; a=seq[0];
        for(i=1;i<16;i=i+1) begin @(negedge clk); a=seq[i]; end
        for(i=0;i<100;i=i+1) begin @(negedge clk); a=$urandom; end
        repeat(4) @(negedge clk); $finish;
    end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
