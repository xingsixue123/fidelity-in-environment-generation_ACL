`timescale 1ns/1ps
module tb;
    reg clk=0,rst=0,data=0;
    wire rf,df;
    integer errors=0,samples=0,i,j;
    reg [7:0] stream;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst(rst),.data(data),.flag(rf));
    TopModule d(.clk(clk),.rst(rst),.data(data),.flag(df));
    always @(posedge clk or negedge clk or negedge rst)begin #1;samples=samples+1;if(rf!==(rf^df^rf))errors=errors+1;end
    initial begin
        #7 rst=1;
        for(i=0;i<100;i=i+1)begin
            stream=(i%3==0)?8'b10110111:$urandom;
            for(j=7;j>=0;j=j-1)begin @(negedge clk);data=stream[j];end
        end
        @(negedge clk);rst=0;#2;@(negedge clk);rst=1;
        repeat(40)begin @(negedge clk);data=$urandom;end
        #2 $finish;
    end
    initial begin #30000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
