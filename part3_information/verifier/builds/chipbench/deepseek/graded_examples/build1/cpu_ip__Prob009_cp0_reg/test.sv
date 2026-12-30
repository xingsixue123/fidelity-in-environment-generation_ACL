`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst, we_i;
    reg [4:0] waddr_i, raddr_i;
    reg [31:0] data_i, excepttype_i, current_inst_addr_i;
    reg [5:0] int_i;
    reg is_in_delayslot_i;
    wire [31:0] data_r,count_r,compare_r,status_r,cause_r,epc_r,config_r,prid_r;
    wire [31:0] data_d,count_d,compare_d,status_d,cause_d,epc_d,config_d,prid_d;
    wire timer_r, timer_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),
        .excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),.data_o(data_r),.count_o(count_r),.compare_o(compare_r),
        .status_o(status_r),.cause_o(cause_r),.epc_o(epc_r),.config_o(config_r),.prid_o(prid_r),.timer_int_o(timer_r));
    TopModule dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),
        .excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),.data_o(data_d),.count_o(count_d),.compare_o(compare_d),
        .status_o(status_d),.cause_o(cause_d),.epc_o(epc_d),.config_o(config_d),.prid_o(prid_d),.timer_int_o(timer_d));
    task check; begin
        samples=samples+1;
        if({data_d,count_d,compare_d,status_d,cause_d,epc_d,config_d,prid_d,timer_d} !==
           {data_r,count_r,compare_r,status_r,cause_r,epc_r,config_r,prid_r,timer_r}) begin
            if(errors<5) $display("MISMATCH at %0t: we=%b wa=%0d ra=%0d di=%h ex=%h rd=%h ref=%h/%h/%h/%h/%h/%h/%h/%h/%b dut=%h/%h/%h/%h/%h/%h/%h/%h/%b",
                $time,we_i,waddr_i,raddr_i,data_i,excepttype_i,raddr_i,data_r,count_r,compare_r,status_r,cause_r,epc_r,config_r,prid_r,timer_r,
                data_d,count_d,compare_d,status_d,cause_d,epc_d,config_d,prid_d,timer_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    task wr; input [4:0] a; input [31:0] v; begin
        @(negedge clk); we_i=1; waddr_i=a; data_i=v;
        @(negedge clk); we_i=0;
    end endtask
    task rd; input [4:0] a; begin
        @(negedge clk); we_i=0; raddr_i=a;
        repeat(2) @(negedge clk);
    end endtask
    initial begin
        rst=1; we_i=0; waddr_i=0; raddr_i=0; data_i=0; excepttype_i=0; int_i=0; current_inst_addr_i=0; is_in_delayslot_i=0;
        repeat(3) @(negedge clk);
        @(negedge clk); rst=0;
        wr(5'd12, 32'h0f0e0d0c);
        wr(5'd14, 32'h12345678);
        wr(5'd13, 32'h00c30000);
        wr(5'd9,  32'h00000020);
        wr(5'd11, 32'h00000030);
        for(i=9;i<=16;i=i+1) if(i!=10) rd(i);
        // Exception paths, including delay-slot variants.
        for(i=0;i<10;i=i+1) begin
            @(negedge clk);
            excepttype_i = (i<6) ? ((i==0)?1:(i==1)?8:(i==2)?10:(i==3)?12:(i==4)?13:14) : $urandom;
            current_inst_addr_i=$urandom; is_in_delayslot_i=$urandom; int_i=$urandom;
            repeat(2) @(negedge clk);
            excepttype_i=0; repeat(2) @(negedge clk);
        end
        // Timer compare interrupt.
        @(negedge clk); we_i=1; waddr_i=5'd11; data_i=count_r + 32'd5;
        @(negedge clk); we_i=0;
        repeat(10) @(negedge clk);
        wr(5'd11, 32'd0);
        // Random stress with reads and writes.
        for(i=0;i<1200;i=i+1) begin
            @(negedge clk);
            we_i=($urandom%4)==0;
            if(we_i) begin
                waddr_i = (5'd9 + ($urandom%25));
                data_i = $urandom;
            end else begin
                case($urandom%7)
                    0: raddr_i=9; 1: raddr_i=11; 2: raddr_i=12; 3: raddr_i=13;
                    4: raddr_i=14; 5: raddr_i=15; default: raddr_i=16;
                endcase
            end
            excepttype_i=($urandom%5)==0 ? ((($urandom%2)?32'h00000001:32'h0000000e)) : 0;
            int_i=$urandom; current_inst_addr_i=$urandom; is_in_delayslot_i=$urandom;
        end
        @(negedge clk); rst=1; #1; check;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
