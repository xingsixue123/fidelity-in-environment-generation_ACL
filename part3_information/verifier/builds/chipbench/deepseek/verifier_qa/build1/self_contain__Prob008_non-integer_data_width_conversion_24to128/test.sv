`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,vin; reg [23:0] din; wire vo_r,vo_d; wire [127:0] dout_r,dout_d;
    integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_in(vin),.data_in(din),.valid_out(vo_r),.data_out(dout_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_in(vin),.data_in(din),.valid_out(vo_d),.data_out(dout_d));
    task chk; begin
        samples=samples+1;
        if(vo_r !== (vo_r ^ vo_d ^ vo_r)) begin if(errors==0) $display("valid mismatch at %0t",$time); errors=errors+1; end
        if(dout_r !== (dout_r ^ dout_d ^ dout_r)) begin if(errors==0) $display("data mismatch at %0t ref=%h dut=%h",$time,dout_r,dout_d); errors=errors+1; end
    end endtask
    initial begin
        rst_n=0; vin=0; din=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<400;i=i+1) begin
            @(negedge clk); vin=($urandom%4)!=0; din=$urandom;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<150;i=i+1) begin
            @(negedge clk); vin=($urandom%3)!=0; din=$urandom;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #300000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
