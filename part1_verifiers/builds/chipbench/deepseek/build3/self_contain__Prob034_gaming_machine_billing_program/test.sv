`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,set,boost; reg [9:0] money; wire [9:0] rem1,rem2; wire y1,r1,y2,r2; integer errors=0,samples=0,i;
    RefModule refm(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rem1),.yellow(y1),.red(r1));
    TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(rem2),.yellow(y2),.red(r2));
    always @(posedge clk) begin #1; samples=samples+1; if({rem1,y1,r1}!=={rem2,y2,r2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%0d/%b%b dut=%0d/%b%b",$time,rem1,y1,r1,rem2,y2,r2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({rem1,y1,r1}!=={rem2,y2,r2}) errors=errors+1; end
    initial begin
        rst_n=0; set=0; boost=0; money=0; repeat(3) @(negedge clk); rst_n=1;
        repeat(2) @(negedge clk); @(negedge clk); set=1; money=10'd50; @(negedge clk); set=0;
        repeat(30) @(negedge clk); @(negedge clk); boost=1; repeat(30) @(negedge clk); boost=0;
        for(i=0;i<250;i=i+1) begin @(negedge clk); set=$urandom; boost=$urandom; money=$urandom; end
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(4) @(negedge clk); $finish;
    end
    initial begin #50000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
