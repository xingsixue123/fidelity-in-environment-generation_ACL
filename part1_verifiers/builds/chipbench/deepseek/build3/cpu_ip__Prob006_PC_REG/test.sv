`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,flush,branch_flag_i; reg [5:0] stall; reg [31:0] new_pc,branch_target_address_i;
    wire [31:0] pc1,pc2; wire ce1,ce2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
        .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc1),.ce(ce1));
    TopModule d(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
        .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc2),.ce(ce2));
    always @(posedge clk) begin #1; samples=samples+1;
        if({pc1,ce1}!=={pc2,ce2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%h/%b dut=%h/%b",$time,pc1,ce1,pc2,ce2); end
    end
    initial begin
        rst=1; stall=0; flush=0; new_pc=0; branch_flag_i=0; branch_target_address_i=0;
        repeat(3) @(negedge clk); rst=0;
        repeat(4) @(negedge clk); stall=6'b000001; branch_flag_i=1; branch_target_address_i=32'h100;
        @(negedge clk); flush=1; new_pc=32'h200; stall=6'b000001;
        @(negedge clk); flush=0; stall=0; branch_flag_i=1; branch_target_address_i=32'h300;
        @(negedge clk); branch_flag_i=0;
        for(i=0;i<120;i=i+1) begin @(negedge clk);
            stall=$urandom; flush=($urandom%9==0); branch_flag_i=$urandom;
            new_pc=$urandom; branch_target_address_i=$urandom;
        end
        repeat(4) @(negedge clk); $finish;
    end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
