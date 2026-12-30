`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,data; wire mr,nr,md,nd; integer errors=0,samples=0,i; reg [17:0] seq;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.match(mr),.not_match(nr));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.match(md),.not_match(nd));
    task chk; begin
        samples=samples+1;
        if({mr,nr} !== ({mr,nr} ^ {md,nd} ^ {mr,nr})) begin if(errors==0) $display("First mismatch at %0t ref=%b%b dut=%b%b",$time,mr,nr,md,nd); errors=errors+1; end
    end endtask
    initial begin
        rst_n=0; data=0; seq=18'b00_011100_1101_011100;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=17;i>=0;i=i-1) begin @(negedge clk); data=seq[i]; @(posedge clk); #1; chk; end
        for(i=0;i<500;i=i+1) begin @(negedge clk); data=$urandom&1; @(posedge clk); #1; chk; end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<80;i=i+1) begin @(negedge clk); data=$urandom&1; @(posedge clk); #1; chk; end
        // directed async-reset check while match is high
        @(negedge clk); rst_n=0; @(posedge clk); @(negedge clk); rst_n=1;
        for (i=5;i>=0;i=i-1) begin
            data = (i==5)?0:(i==4)?1:(i==3)?1:(i==2)?1:(i==1)?0:0;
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
