`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst, d1, d2, sel;
    wire out1_r,out2_r,out3_r,out1_d,out2_d,out3_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_r),.out2(out2_r),.out3(out3_r));
    TopModule dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_d),.out2(out2_d),.out3(out3_d));
    task check; begin
        samples=samples+1;
        if({out1_d,out2_d,out3_d}!=={out1_r,out2_r,out3_r}) begin
            if(errors<5) $display("MISMATCH at %0t: d1=%b d2=%b sel=%b ref=%b%b%b dut=%b%b%b",$time,d1,d2,sel,out1_r,out2_r,out3_r,out1_d,out2_d,out3_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst=0; d1=0; d2=0; sel=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst=1;
        for(i=0;i<4000;i=i+1) begin
            @(negedge clk);
            d1=($urandom%3)==0;
            d2=($urandom%3)==0;
            sel=($urandom%2)==0;
        end
        @(negedge clk); rst=0; #1; check;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
