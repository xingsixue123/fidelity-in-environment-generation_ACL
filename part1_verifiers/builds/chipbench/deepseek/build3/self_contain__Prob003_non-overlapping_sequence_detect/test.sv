`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,data; wire m1,n1,m2,n2; integer errors=0,samples=0,i;
    reg [0:71] stream;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.match(m1),.not_match(n1));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.match(m2),.not_match(n2));
    always @(posedge clk) begin #1; samples=samples+1; if({m1,n1}!=={m2,n2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t data=%b ref=%b%b dut=%b%b",$time,data,m1,n1,m2,n2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({m1,n1}!=={m2,n2}) errors=errors+1; end
    initial begin
        rst_n=0; data=0; repeat(3) @(negedge clk); rst_n=1;
        stream=72'b011100_101010_011100_111111_000000_011101_011100_101011; data=stream[0];
        for(i=1;i<72;i=i+1) begin @(negedge clk); data=stream[i]; end
        for(i=0;i<60;i=i+1) begin @(negedge clk); data=$urandom; end
        repeat(4) @(negedge clk); $finish;
    end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
