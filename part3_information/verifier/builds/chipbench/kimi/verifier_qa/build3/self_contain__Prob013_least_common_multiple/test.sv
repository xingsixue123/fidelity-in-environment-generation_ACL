`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,vld_in=0;
    reg [7:0] A=0,B=0;
    wire [15:0] rl,dl;
    wire [7:0] rm,dm;
    wire rv,dv;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(rl),.mcd_out(rm),.vld_out(rv));
    TopModule d(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(dl),.mcd_out(dm),.vld_out(dv));
    always @(posedge clk or negedge clk or negedge rst_n)begin
        #1;samples=samples+1;
        if(rv!==(rv^dv^rv))errors=errors+1;
        else if(rv===1'b1 && ({rl,rm}!==({rl,rm}^{dl,dm}^{rl,rm})))errors=errors+1;
    end
    task request(input[7:0]aa,input[7:0]bb);
        begin @(negedge clk);A=aa;B=bb;vld_in=1;@(negedge clk);vld_in=0;end
    endtask
    initial begin
        #2;rst_n=0;#5;rst_n=1;
        request(8'd12,8'd18);
        wait(rv===1);@(negedge clk);
        request(8'd7,8'd5);
        wait(rv===1);@(negedge clk);
        request(8'd255,8'd1);
        request(8'd2,8'd4);request(8'd0,8'd9);request(8'd33,8'd27);
        repeat(600)begin @(negedge clk);A=$urandom;B=$urandom;vld_in=$urandom;end
        #2 $finish;
    end
    initial begin #30000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
