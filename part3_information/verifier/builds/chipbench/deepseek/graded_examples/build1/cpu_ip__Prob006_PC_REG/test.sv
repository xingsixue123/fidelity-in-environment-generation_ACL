`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst, flush, branch_flag_i;
    reg [5:0] stall;
    reg [31:0] new_pc, branch_target_address_i;
    wire [31:0] pc_r, pc_d;
    wire ce_r, ce_d;
    integer errors=0, samples=0, i;
    reg checking=0;
    RefModule refmod(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
        .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_r),.ce(ce_r));
    TopModule dut(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
        .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_d),.ce(ce_d));
    task check; begin
        samples=samples+1;
        if({pc_d,ce_d}!=={pc_r,ce_r}) begin
            if(errors<5) $display("MISMATCH at %0t: rst=%b flush=%b stall=%b bf=%b ref=%h/%b dut=%h/%b",$time,rst,flush,stall,branch_flag_i,pc_r,ce_r,pc_d,ce_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; if(checking) check; end
    initial begin
        rst=1; stall=0; flush=0; new_pc=0; branch_flag_i=0; branch_target_address_i=0;
        repeat(3) @(negedge clk);
        @(negedge clk); rst=0; checking=1;
        for(i=0;i<2000;i=i+1) begin
            @(negedge clk);
            rst=($urandom%20)==0;
            flush=($urandom%6)==0;
            stall=$urandom;
            branch_flag_i=$urandom;
            new_pc=$urandom;
            branch_target_address_i=$urandom;
        end
        @(negedge clk); rst=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
