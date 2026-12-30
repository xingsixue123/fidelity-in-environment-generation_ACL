`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,valid_a,data_a; wire ra1,vb1,ra2,vb2; wire [5:0] db1,db2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ra1),.valid_b(vb1),.data_b(db1));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ra2),.valid_b(vb2),.data_b(db2));
    always @(posedge clk) begin #1; samples=samples+1; if({ra1,vb1,db1}!=={ra2,vb2,db2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%b%b%h dut=%b%b%h",$time,ra1,vb1,db1,ra2,vb2,db2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({ra1,vb1,db1}!=={ra2,vb2,db2}) errors=errors+1; end
    initial begin
        rst_n=0; valid_a=0; data_a=0; repeat(3) @(negedge clk); rst_n=1;
        @(negedge clk); valid_a=1; data_a=1; // presented while ready expected low
        for(i=0;i<30;i=i+1) begin @(negedge clk); valid_a=$urandom; data_a=$urandom; end
        repeat(3) @(negedge clk); valid_a=0; repeat(4) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
