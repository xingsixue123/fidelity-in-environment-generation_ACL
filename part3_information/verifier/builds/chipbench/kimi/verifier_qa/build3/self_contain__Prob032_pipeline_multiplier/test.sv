`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0;reg[3:0]mul_a=0,mul_b=0;wire[7:0]rm,dm;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(rm));TopModule d(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(dm));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rm!==(rm^dm^rm))errors=errors+1;end
    initial begin
        #7 rst_n=1;for(i=0;i<256;i=i+1)begin @(negedge clk);mul_a=i[7:4];mul_b=i[3:0];end
        repeat(500)begin @(negedge clk);mul_a=$urandom;mul_b=$urandom;end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;repeat(20)begin @(negedge clk);mul_a=$urandom;mul_b=$urandom;end #2 $finish;
    end
    initial begin #20000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
