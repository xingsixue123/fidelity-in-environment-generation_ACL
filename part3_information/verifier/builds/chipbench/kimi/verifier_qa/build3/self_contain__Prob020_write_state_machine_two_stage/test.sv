`timescale 1ns/1ps
module tb;
    reg clk=0,rst=0,data=0;
    wire rf,df;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst(rst),.data(data),.flag(rf));
    TopModule d(.clk(clk),.rst(rst),.data(data),.flag(df));
    always @(posedge clk or negedge clk or negedge rst)begin #1;samples=samples+1;if(rf!==(rf^df^rf))errors=errors+1;end
    initial begin
        #7 rst=1;
        for(i=0;i<1000;i=i+1)begin @(negedge clk);data=(i%13<6)?1:$urandom;end
        @(negedge clk);rst=0;#2;@(negedge clk);rst=1;
        repeat(30)begin @(negedge clk);data=1;end
        #2 $finish;
    end
    initial begin #30000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
