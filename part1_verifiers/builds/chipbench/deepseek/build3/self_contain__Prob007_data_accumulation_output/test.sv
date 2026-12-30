`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,valid_a,ready_b; reg [7:0] data_in;
    wire ra1,vb1,ra2,vb2; wire [9:0] do1,do2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ra1),.valid_b(vb1),.data_out(do1));
    TopModule d(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ra2),.valid_b(vb2),.data_out(do2));
    always @(posedge clk) begin #1; samples=samples+1; if({ra1,vb1,do1}!=={ra2,vb2,do2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%b%b%0d dut=%b%b%0d",$time,ra1,vb1,do1,ra2,vb2,do2); end end
    initial begin
        rst_n=0; valid_a=0; ready_b=1; data_in=0; repeat(3) @(negedge clk); rst_n=1;
        for(i=0;i<8;i=i+1) begin @(negedge clk); valid_a=1; data_in=i*13; end
        @(negedge clk); ready_b=0;
        repeat(6) @(negedge clk);
        @(negedge clk); ready_b=1;
        for(i=0;i<150;i=i+1) begin @(negedge clk); valid_a=$urandom; ready_b=$urandom; data_in=$urandom; end
        repeat(5) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
