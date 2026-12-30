`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; wire [5:0] second_r,minute_r,second_d,minute_d;
    wire [11:0] all_r={second_r,minute_r}, all_d={second_d,minute_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.second(second_r),.minute(minute_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.second(second_d),.minute(minute_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b ref=%b dut=%b",$time,rst_n,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; repeat(3) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(3720) @(negedge clk);
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(150) @(negedge clk);
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
