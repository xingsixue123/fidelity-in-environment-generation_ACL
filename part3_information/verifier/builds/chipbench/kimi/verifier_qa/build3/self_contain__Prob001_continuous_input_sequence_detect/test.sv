`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,a=0;
    wire rm,dm;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.match(rm));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.match(dm));
    always @(posedge clk or negedge clk or negedge rst_n) begin #1;samples=samples+1;if(rm!==(rm^dm^rm))errors=errors+1;end
    initial begin
        #2;rst_n=0;#7;rst_n=1;
        for(i=0;i<100;i=i+1) begin
            @(negedge clk);
            case(i%12)
                0:a=0;1:a=1;2:a=1;3:a=1;4:a=0;5:a=0;6:a=0;7:a=1;
                default:a=$urandom;
            endcase
        end
        @(negedge clk);rst_n=0;a=1;#2;
        @(negedge clk);rst_n=1;
        repeat(30)begin @(negedge clk);a=$urandom;end
        #2 $finish;
    end
    initial begin #10000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
