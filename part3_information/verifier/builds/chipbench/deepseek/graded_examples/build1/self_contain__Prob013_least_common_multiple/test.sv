`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, vld_in;
    reg [7:0] A, B;
    wire [15:0] lcm_r, lcm_d;
    wire [7:0] mcd_r, mcd_d;
    wire vld_r, vld_d;
    integer errors=0, samples=0, i;
    reg [7:0] av [0:11];
    reg [7:0] bv [0:11];
    RefModule refmod(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_r),.mcd_out(mcd_r),.vld_out(vld_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_d),.mcd_out(mcd_d),.vld_out(vld_d));
    task check; begin
        samples=samples+1;
        if({lcm_d,mcd_d,vld_d}!=={lcm_r,mcd_r,vld_r}) begin
            if(errors<5) $display("MISMATCH at %0t: A=%0d B=%0d ref=%0d/%0d/%b dut=%0d/%0d/%b",$time,A,B,lcm_r,mcd_r,vld_r,lcm_d,mcd_d,vld_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        av[0]=4;  bv[0]=6;    av[1]=0;   bv[1]=5;
        av[2]=7;  bv[2]=0;    av[3]=0;   bv[3]=0;
        av[4]=255;bv[4]=1;    av[5]=13;  bv[5]=17;
        av[6]=8;  bv[6]=8;    av[7]=255; bv[7]=255;
        av[8]=252;bv[8]=105;  av[9]=1;   bv[9]=255;
        av[10]=120;bv[10]=36; av[11]=9;  bv[11]=6;
        rst_n=0; vld_in=0; A=0; B=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<12;i=i+1) begin
            @(negedge clk); A=av[i]; B=bv[i]; vld_in=1;
            @(negedge clk); vld_in=0;
            repeat(650) @(negedge clk);
        end
        for(i=0;i<20;i=i+1) begin
            @(negedge clk); A=$urandom; B=$urandom; vld_in=1;
            @(negedge clk); vld_in=0;
            repeat(650) @(negedge clk);
        end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
