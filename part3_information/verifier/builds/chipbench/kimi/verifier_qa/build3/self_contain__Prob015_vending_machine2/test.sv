`timescale 1ns/1ps
module tb;
    reg clk=0,rst=0,d1=0,d2=0,sel=0;
    wire r1,r2,r3,o1,o2,o3;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(r1),.out2(r2),.out3(r3));
    TopModule d(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(o1),.out2(o2),.out3(o3));
    always @(posedge clk or negedge clk or negedge rst)begin #1;samples=samples+1;if({r1,r2,r3}!==({r1,r2,r3}^{o1,o2,o3}^{r1,r2,r3}))errors=errors+1;end
    initial begin
        #7 rst=1;
        for(i=0;i<1000;i=i+1)begin
            @(negedge clk);d1=$urandom_range(0,2)==0;d2=$urandom_range(0,2)==0;sel=$urandom;
            if(i%41<8)begin d1=1;d2=0;sel=(i%82)==0;end
        end
        @(negedge clk);rst=0;d1=1;#2;@(negedge clk);rst=1;
        repeat(100)begin @(negedge clk);d1=$urandom;d2=$urandom;sel=$urandom;end
        #2 $finish;
    end
    initial begin #30000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
