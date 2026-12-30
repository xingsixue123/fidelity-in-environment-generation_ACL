`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,mode; wire z1,z2; wire [3:0] n1,n2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.mode(mode),.number(n1),.zero(z1));
    TopModule d(.clk(clk),.rst_n(rst_n),.mode(mode),.number(n2),.zero(z2));
    always @(posedge clk) begin #1; samples=samples+1; if({n1,z1}!=={n2,z2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t mode=%b ref=%h/%b dut=%h/%b",$time,mode,n1,z1,n2,z2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({n1,z1}!=={n2,z2}) errors=errors+1; end
    initial begin
        rst_n=0; mode=1; repeat(3) @(negedge clk); rst_n=1; repeat(25) @(negedge clk);
        @(negedge clk); mode=0; repeat(25) @(negedge clk);
        for(i=0;i<150;i=i+1) begin @(negedge clk); mode=$urandom; end
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(4) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
