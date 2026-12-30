`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst, data; wire fr,fd; integer errors=0,samples=0,i; reg [15:0] pat;
    RefModule r(.clk(clk),.rst(rst),.data(data),.flag(fr));
    TopModule d(.clk(clk),.rst(rst),.data(data),.flag(fd));
    task chk; begin samples=samples+1; if(fr !== (fr ^ fd ^ fr)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,fr,fd); errors=errors+1; end end endtask
    initial begin
        rst=0; data=0; pat=16'b1011_0111_1011_0000;
        repeat(3) @(negedge clk);
        rst=1;
        for(i=15;i>=0;i=i-1) begin @(negedge clk); data=pat[i]; @(posedge clk); #1; chk; end
        for(i=0;i<500;i=i+1) begin @(negedge clk); data=$urandom&1; @(posedge clk); #1; chk; end
        @(negedge clk); rst=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst=1;
        for(i=0;i<80;i=i+1) begin @(negedge clk); data=$urandom&1; @(posedge clk); #1; chk; end
        // directed async-reset check while flag is high
        @(negedge clk); rst=0; @(posedge clk); @(negedge clk); rst=1;
        for (i=3;i>=0;i=i-1) begin
            data = (i==3)?1:(i==2)?0:(i==1)?1:1;
            @(posedge clk); #1; chk;
            if (i!=0) @(negedge clk);
        end
        @(posedge clk); #1; chk;
        @(negedge clk); rst=0; #1; chk;
        #2; rst=1; #1; chk;
        @(posedge clk); #1; chk;
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
