`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,data=0,data_valid=0;
    wire rm,dm;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(rm));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(dm));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rm!==(rm^dm^rm))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<1000;i=i+1)begin
            @(negedge clk);data_valid=($urandom_range(0,3)!=0);data=$urandom;
            case(i%25)
                0:begin data_valid=1;data=0;end
                1:begin data_valid=1;data=1;end
                2:begin data_valid=1;data=1;end
                3:begin data_valid=1;data=0;end
                4:begin data_valid=1;data=0;end
                5:data_valid=0;
            endcase
        end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        repeat(30)begin @(negedge clk);data_valid=1;data=$urandom;end
        #2 $finish;
    end
    initial begin #30000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
