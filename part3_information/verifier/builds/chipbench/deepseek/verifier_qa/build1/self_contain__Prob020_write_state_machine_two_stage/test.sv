`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,data; wire fr,fd; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.data(data),.flag(fr));
    TopModule d(.clk(clk),.rst(rst),.data(data),.flag(fd));
    task chk; begin samples=samples+1; if(fr !== (fr ^ fd ^ fr)) begin if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,fr,fd); errors=errors+1; end end endtask
    initial begin
        rst=0; data=0;
        repeat(3) @(negedge clk);
        rst=1;
        for(i=0;i<400;i=i+1) begin @(negedge clk); data=$urandom&1; @(posedge clk); #1; chk; end
        @(negedge clk); rst=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst=1;
        for(i=0;i<80;i=i+1) begin @(negedge clk); data=$urandom&1; @(posedge clk); #1; chk; end
        // directed async-reset check while flag is high
        @(negedge clk); rst=0; @(posedge clk); @(negedge clk); rst=1;
        for (i=0;i<4;i=i+1) begin
            data=1;
            @(posedge clk); #1; chk;
            if (i!=3) @(negedge clk);
        end
        @(negedge clk); rst=0; #2; rst=1; #1; chk;
        @(posedge clk); #1; chk;
        $finish;
    end
    initial begin #150000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
