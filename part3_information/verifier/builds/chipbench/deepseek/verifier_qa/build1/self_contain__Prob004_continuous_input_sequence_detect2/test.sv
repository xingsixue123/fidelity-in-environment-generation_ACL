`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,data,dv; wire mr,md; integer errors=0,samples=0,i; reg [23:0] seq;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(dv),.match(mr));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(dv),.match(md));
    task chk; begin samples=samples+1; if(mr !== (mr ^ md ^ mr)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,mr,md); errors=errors+1; end end endtask
    initial begin
        rst_n=0; data=0; dv=0; seq=24'b0110_0110_0110_1011_0110_1010;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=23;i>=0;i=i-1) begin @(negedge clk); data=seq[i]; dv=1; @(posedge clk); #1; chk; end
        for(i=0;i<600;i=i+1) begin @(negedge clk); data=$urandom&1; dv=($urandom%5)!=0; @(posedge clk); #1; chk; end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<100;i=i+1) begin @(negedge clk); data=$urandom&1; dv=($urandom%4)!=0; @(posedge clk); #1; chk; end
        // directed async-reset check while match is high
        @(negedge clk); rst_n=0; @(posedge clk); @(negedge clk); rst_n=1;
        for (i=3;i>=0;i=i-1) begin
            data = (i==3)?0:(i==2)?1:(i==1)?1:0; dv=1;
            @(posedge clk); #1; chk;
            if (i!=0) @(negedge clk);
        end
        @(negedge clk); rst_n=0; #2; rst_n=1; #1; chk;
        @(posedge clk); #1; chk;
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
