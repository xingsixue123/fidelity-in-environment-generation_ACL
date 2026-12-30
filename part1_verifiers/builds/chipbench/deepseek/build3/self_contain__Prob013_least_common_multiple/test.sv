`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,vld_in; reg [7:0] A,B; wire [15:0] l1,l2; wire [7:0] g1,g2; wire v1,v2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(l1),.mcd_out(g1),.vld_out(v1));
    TopModule d(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(l2),.mcd_out(g2),.vld_out(v2));
    always @(posedge clk) begin #1; samples=samples+1; if({l1,g1,v1}!=={l2,g2,v2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t A=%0d B=%0d ref=%0d/%0d/%b dut=%0d/%0d/%b",$time,A,B,l1,g1,v1,l2,g2,v2); end end
    task calc(input [7:0] aa, input [7:0] bb);
        begin @(negedge clk); A=aa; B=bb; vld_in=1; @(negedge clk); vld_in=0; repeat(80) @(negedge clk); end
    endtask
    initial begin
        rst_n=0; A=0;B=0;vld_in=0; repeat(3) @(negedge clk); rst_n=1; repeat(3) @(negedge clk);
        calc(8'd12,8'd18); calc(8'd7,8'd5); calc(8'd0,8'd9); calc(8'd9,8'd0); calc(8'd1,8'd255);
        for(i=0;i<8;i=i+1) calc($urandom, $urandom);
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
