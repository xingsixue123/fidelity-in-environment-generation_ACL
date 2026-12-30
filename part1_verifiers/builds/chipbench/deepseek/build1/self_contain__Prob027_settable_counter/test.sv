`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,set; reg [3:0] set_num;
    wire zero_r,zero_d; wire [3:0] number_r,number_d;
    wire [4:0] all_r={zero_r,number_r}, all_d={zero_d,number_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_r),.number(number_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_d),.number(number_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b set=%b sn=%h ref=%b dut=%b",$time,rst_n,set,set_num,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;set=0;set_num=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(40) @(negedge clk);
        @(negedge clk); set=1; set_num=4'hA;
        @(negedge clk); set=0;
        repeat(10) @(negedge clk);
        @(negedge clk); set=1; set_num=4'h0;
        @(negedge clk); set=0;
        repeat(10) @(negedge clk);
        for(i=0;i<300;i=i+1) begin @(negedge clk); set=($urandom%6==0); set_num=$urandom; if(i%80==0) rst_n=($urandom%6==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
