`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,we; reg [4:0] waddr,raddr; reg [31:0] din,et,cur; reg [5:0] inti; reg dslot;
    wire [31:0] do_r,do_d,count_r,count_d,comp_r,comp_d,stat_r,stat_d,cause_r,cause_d,epc_r,epc_d,cfg_r,cfg_d,prid_r,prid_d;
    wire tir,tid; integer errors=0,samples=0,i; integer a;
    RefModule r(.clk(clk),.rst(rst),.we_i(we),.waddr_i(waddr),.raddr_i(raddr),.data_i(din),.excepttype_i(et),.int_i(inti),.current_inst_addr_i(cur),.is_in_delayslot_i(dslot),
        .data_o(do_r),.count_o(count_r),.compare_o(comp_r),.status_o(stat_r),.cause_o(cause_r),.epc_o(epc_r),.config_o(cfg_r),.prid_o(prid_r),.timer_int_o(tir));
    TopModule d(.clk(clk),.rst(rst),.we_i(we),.waddr_i(waddr),.raddr_i(raddr),.data_i(din),.excepttype_i(et),.int_i(inti),.current_inst_addr_i(cur),.is_in_delayslot_i(dslot),
        .data_o(do_d),.count_o(count_d),.compare_o(comp_d),.status_o(stat_d),.cause_o(cause_d),.epc_o(epc_d),.config_o(cfg_d),.prid_o(prid_d),.timer_int_o(tid));
    task chk; begin
        samples=samples+1;
        if(do_r !== (do_r ^ do_d ^ do_r)) begin if(errors==0) $display("data_o mismatch at %0t ref=%h dut=%h",$time,do_r,do_d); errors=errors+1; end
        if(count_r !== (count_r ^ count_d ^ count_r)) begin if(errors==0) $display("count mismatch at %0t ref=%h dut=%h",$time,count_r,count_d); errors=errors+1; end
        if(comp_r !== (comp_r ^ comp_d ^ comp_r)) begin if(errors==0) $display("compare mismatch at %0t",$time); errors=errors+1; end
        if(stat_r !== (stat_r ^ stat_d ^ stat_r)) begin if(errors==0) $display("status mismatch at %0t ref=%h dut=%h",$time,stat_r,stat_d); errors=errors+1; end
        if(cause_r !== (cause_r ^ cause_d ^ cause_r)) begin if(errors==0) $display("cause mismatch at %0t ref=%h dut=%h",$time,cause_r,cause_d); errors=errors+1; end
        if(epc_r !== (epc_r ^ epc_d ^ epc_r)) begin if(errors==0) $display("epc mismatch at %0t ref=%h dut=%h",$time,epc_r,epc_d); errors=errors+1; end
        if(cfg_r !== (cfg_r ^ cfg_d ^ cfg_r)) begin if(errors==0) $display("config mismatch at %0t",$time); errors=errors+1; end
        if(prid_r !== (prid_r ^ prid_d ^ prid_r)) begin if(errors==0) $display("prid mismatch at %0t",$time); errors=errors+1; end
        if(tir !== (tir ^ tid ^ tir)) begin if(errors==0) $display("timer mismatch at %0t ref=%b dut=%b",$time,tir,tid); errors=errors+1; end
    end endtask
    task wr; input [4:0] wa; input [31:0] dv; begin
        @(negedge clk); we=1; waddr=wa; din=dv; raddr=wa;
        @(posedge clk); #1; chk;
        @(negedge clk); we=0;
    end endtask
    task rd; input [4:0] ra; begin
        @(negedge clk); we=0; raddr=ra;
        @(posedge clk); #1; chk;
    end endtask
    always @(posedge clk) #1 chk;
    initial begin
        rst=1; we=0; waddr=0; raddr=0; din=0; et=0; inti=0; cur=0; dslot=0;
        repeat(3) @(negedge clk);
        rst=0;
        rd(5'd0);
        rd(5'd9); rd(5'd11); rd(5'd12); rd(5'd13); rd(5'd14); rd(5'd15); rd(5'd16);
        wr(5'd9,32'd100);
        rd(5'd9);
        wr(5'd11,32'd104);
        repeat(8) @(posedge clk); #1; chk;
        wr(5'd11,32'd0);
        wr(5'd12,32'h00000000);
        wr(5'd14,32'h12345678);
        @(negedge clk); inti=6'b101010;
        wr(5'd13,32'h00C00300);
        rd(5'd13); rd(5'd12); rd(5'd14);
        // syscall in EXL=0
        @(negedge clk); we=0; et=32'h8; cur=32'h100; dslot=0; inti=6'd0; raddr=5'd12;
        @(posedge clk); #1; chk;
        @(negedge clk); et=0; raddr=5'd14; @(posedge clk); #1; chk;
        // invalid instruction while EXL=1, delay slot
        @(negedge clk); et=32'hA; cur=32'h200; dslot=1; raddr=5'd13;
        @(posedge clk); #1; chk;
        @(negedge clk); et=0;
        // ERET clears EXL
        @(negedge clk); et=32'hE; dslot=0; raddr=5'd12; @(posedge clk); #1; chk;
        @(negedge clk); et=0;
        // overflow in delay slot with EXL=0
        @(negedge clk); et=32'hC; cur=32'h300; dslot=1; raddr=5'd14; @(posedge clk); #1; chk;
        @(negedge clk); et=0;
        @(negedge clk); et=32'hE; @(posedge clk); #1; chk;
        // interrupt always updates EPC/BD
        @(negedge clk); et=32'h1; cur=32'h400; dslot=0; inti=6'h3F; raddr=5'd13; @(posedge clk); #1; chk;
        @(negedge clk); et=0; inti=0;
        @(negedge clk); et=32'hE; @(posedge clk); #1; chk;
        @(negedge clk); et=0;
        // unlisted exception changes nothing except IP
        @(negedge clk); et=32'h2; inti=6'h15; cur=32'h500; dslot=0; raddr=5'd13; @(posedge clk); #1; chk;
        @(negedge clk); et=0; inti=0;
        // random traffic
        for(i=0;i<800;i=i+1) begin
            @(negedge clk);
            a=$urandom_range(0,8);
            case(a)
                0: raddr=5'd9; 1: raddr=5'd11; 2: raddr=5'd12; 3: raddr=5'd13;
                4: raddr=5'd14; 5: raddr=5'd15; 6: raddr=5'd16; 7: raddr=5'd0; default: raddr=5'd12;
            endcase
            et = ((($urandom%6)==0) ? (($urandom%14)+1) : 0);
            we = (et==0) && ((($urandom%5)==0));
            waddr = $urandom_range(9,14);
            din=$urandom; inti=$urandom; cur=$urandom; dslot=$urandom&1;
            if(raddr==5'd0) raddr=5'd12;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #400000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
