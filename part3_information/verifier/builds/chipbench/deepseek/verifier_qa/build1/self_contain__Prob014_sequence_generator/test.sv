`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; wire dr,dd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(dr));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(dd));
    task chk; begin samples=samples+1; if(dr !== (dr ^ dd ^ dr)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,dr,dd); errors=errors+1; end end endtask
    initial begin
        rst_n=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<120;i=i+1) begin @(posedge clk); #1; chk; end
        while (dr !== 1'b1) @(negedge clk);
        rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<40;i=i+1) begin @(posedge clk); #1; chk; end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
