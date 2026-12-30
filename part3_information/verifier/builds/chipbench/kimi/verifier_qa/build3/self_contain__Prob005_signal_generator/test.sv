`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0;reg[1:0]wave_choice=0;wire[4:0]rw,dw;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(rw));TopModule d(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(dw));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rw!==(rw^dw^rw))errors=errors+1;end
    initial begin
        #7 rst_n=1;wave_choice=0;repeat(45)@(negedge clk);wave_choice=1;repeat(50)@(negedge clk);
        wave_choice=2;repeat(50)@(negedge clk);wave_choice=0;repeat(25)@(negedge clk);
        for(i=0;i<600;i=i+1)begin @(negedge clk);if(i%29==0)wave_choice=$urandom_range(0,2);end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;wave_choice=0;repeat(30)@(negedge clk);#2 $finish;
    end
    initial begin #25000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
