`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,a=0;
    wire rm,dm;
    integer errors=0,samples=0,i,j;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.match(rm));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.match(dm));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rm!==(rm^dm^rm))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<40;i=i+1)begin
            for(j=0;j<9;j=j+1)begin
                @(negedge clk);
                case(j)0:a=0;1:a=1;2:a=1;6:a=1;7:a=1;8:a=0;default:a=$urandom;endcase
            end
            repeat(2)begin @(negedge clk);a=$urandom;end
        end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        repeat(100)begin @(negedge clk);a=$urandom;end
        #2 $finish;
    end
    initial begin #20000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
