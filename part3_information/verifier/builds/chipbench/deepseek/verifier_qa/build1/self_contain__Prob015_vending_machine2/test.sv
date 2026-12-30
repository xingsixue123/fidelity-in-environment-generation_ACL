`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,d1,d2,sel; wire o1r,o2r,o3r,o1d,o2d,o3d; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(o1r),.out2(o2r),.out3(o3r));
    TopModule d(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(o1d),.out2(o2d),.out3(o3d));
    task chk; begin
        samples=samples+1;
        if({o1r,o2r,o3r} !== ({o1r,o2r,o3r} ^ {o1d,o2d,o3d} ^ {o1r,o2r,o3r})) begin
            if(errors==0) $display("First mismatch at %0t ref=%b%b%b dut=%b%b%b",$time,o1r,o2r,o3r,o1d,o2d,o3d); errors=errors+1;
        end
    end endtask
    initial begin
        rst=0; d1=0; d2=0; sel=0;
        repeat(3) @(negedge clk);
        rst=1;
        // build a partial balance, then use a short reset pulse between edges
        @(negedge clk); d1=1; d2=0; sel=0;
        @(posedge clk); #1; chk;
        @(negedge clk); d1=1; d2=0;
        @(posedge clk); #1; chk;
        @(negedge clk); d1=0;
        @(posedge clk); #1; chk;
        @(negedge clk); rst=0; #2; rst=1; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); d1=1; d2=0; sel=0;
        @(posedge clk); #1; chk;
        @(negedge clk); d1=0;
        for(i=0;i<600;i=i+1) begin
            @(negedge clk);
            d1=($urandom%3)==0; d2=($urandom%3)==0; sel=$urandom&1;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); rst=0; d1=0; d2=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst=1;
        for(i=0;i<120;i=i+1) begin
            @(negedge clk);
            d1=($urandom%2)==0; d2=($urandom%2)==0; sel=$urandom&1;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
