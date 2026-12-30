`timescale 1ns/1ps
module tb;
    reg clk=0,rst=1,flush=0,branch_flag_i=0;reg[5:0]stall=0;reg[31:0]new_pc=0,branch_target_address_i=0;
    wire[31:0]rp,dp;wire rc,dc;integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(rp),.ce(rc));
    TopModule d(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(dp),.ce(dc));
    always @(posedge clk or negedge clk)begin #1;samples=samples+1;if({rp,rc}!==({rp,rc}^{dp,dc}^{rp,rc}))errors=errors+1;end
    initial begin
        repeat(3)@(negedge clk);rst=0;
        for(i=0;i<2000;i=i+1)begin
            @(negedge clk);stall=$urandom;flush=$urandom_range(0,3)==0;branch_flag_i=$urandom_range(0,2)==0;new_pc=$urandom;branch_target_address_i=$urandom;
            if(i%53==0)begin stall=6'h3f;flush=1;branch_flag_i=1;end
        end
        #2 $finish;
    end
    initial begin #50000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
