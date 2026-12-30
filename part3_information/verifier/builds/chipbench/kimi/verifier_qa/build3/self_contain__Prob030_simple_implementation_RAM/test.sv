`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,read_en=0,write_en=0;
    reg [7:0] read_addr=0,write_addr=0;reg[3:0]write_data=0;
    wire[3:0]rd,dd;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(rd));
    TopModule d(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(dd));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rd!==(rd^dd^rd))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<8;i=i+1)begin @(negedge clk);read_en=1;read_addr=i;write_en=0;end
        for(i=0;i<2000;i=i+1)begin
            @(negedge clk);read_en=$urandom;write_en=$urandom;read_addr=$urandom_range(0,7);write_addr=$urandom_range(0,7);write_data=$urandom;
            if(i%11==0)write_addr=read_addr;
        end
        for(i=0;i<8;i=i+1)begin @(negedge clk);read_en=1;write_en=1;read_addr=i;write_addr=i;write_data=i+1;end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<8;i=i+1)begin @(negedge clk);read_en=0;write_en=1;write_addr=i;write_data=15-i;end
        for(i=0;i<100;i=i+1)begin @(negedge clk);read_en=1;write_en=0;read_addr=$urandom_range(0,7);end
        #2 $finish;
    end
    initial begin #50000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
