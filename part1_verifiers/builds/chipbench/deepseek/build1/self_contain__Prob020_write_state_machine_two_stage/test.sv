`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,data; wire flag_r,flag_d;
    wire all_r=flag_r, all_d=flag_d;
    RefModule r(.clk(clk),.rst(rst),.data(data),.flag(flag_r));
    TopModule d(.clk(clk),.rst(rst),.data(data),.flag(flag_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b data=%b ref=%b dut=%b",$time,rst,data,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst=0;data=0; repeat(4) @(negedge clk);
        @(negedge clk); rst=1;
        repeat(8) @(negedge clk);
        for(i=0;i<4000;i=i+1) begin @(negedge clk); data=$urandom; if(i%700==0) rst=($urandom%5==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
