`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,pass_request; wire [7:0] c1,c2; wire r1,y1,g1,r2,y2,g2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(c1),.red(r1),.yellow(y1),.green(g1));
    TopModule d(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(c2),.red(r2),.yellow(y2),.green(g2));
    always @(posedge clk) begin #1; samples=samples+1; if({c1,r1,y1,g1}!=={c2,r2,y2,g2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%0d/%b%b%b dut=%0d/%b%b%b",$time,c1,r1,y1,g1,c2,r2,y2,g2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({c1,r1,y1,g1}!=={c2,r2,y2,g2}) errors=errors+1; end
    initial begin
        rst_n=0; pass_request=0; repeat(3) @(negedge clk); rst_n=1;
        @(posedge g1);
        repeat(5) @(negedge clk);
        @(negedge clk); pass_request=1;
        repeat(20) @(negedge clk); @(negedge clk); pass_request=0;
        repeat(150) @(negedge clk);
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(30) @(negedge clk);
        $finish;
    end
    initial begin #50000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
