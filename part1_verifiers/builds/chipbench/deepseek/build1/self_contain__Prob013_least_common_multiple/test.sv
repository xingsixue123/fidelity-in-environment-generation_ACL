`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,vld_in; reg [7:0] A,B;
    wire [15:0] lcm_r,lcm_d; wire [7:0] mcd_r,mcd_d; wire vo_r,vo_d;
    wire [41:0] all_r={lcm_r,mcd_r,vo_r}, all_d={lcm_d,mcd_d,vo_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_r),.mcd_out(mcd_r),.vld_out(vo_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_d),.mcd_out(mcd_d),.vld_out(vo_d));
    integer errors=0,samples=0,i,k;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b vi=%b A=%0d B=%0d ref=%b dut=%b",$time,rst_n,vld_in,A,B,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    task run_case(input [7:0] aa, input [7:0] bb);
        begin
            @(negedge clk); A=aa; B=bb; vld_in=1;
            @(negedge clk); vld_in=0;
            repeat(600) @(negedge clk);
        end
    endtask
    initial begin
        rst_n=0;vld_in=0;A=8; B=12; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        run_case(8'd8,8'd12);
        run_case(8'd12,8'd8);
        run_case(8'd7,8'd5);
        run_case(8'd255,8'd1);
        run_case(8'd1,8'd255);
        run_case(8'd17,8'd17);
        run_case(8'd100,8'd75);
        run_case(8'd250,8'd251);
        for(k=0;k<12;k=k+1) begin
            run_case(($urandom%64)+1, ($urandom%64)+1);
        end
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        run_case(8'd36,8'd48);
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
