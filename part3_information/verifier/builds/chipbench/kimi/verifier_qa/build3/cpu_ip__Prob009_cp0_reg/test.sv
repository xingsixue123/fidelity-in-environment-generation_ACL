`timescale 1ns/1ps
module tb;
    reg clk=0,rst=1,we_i=0,is_in_delayslot_i=0;
    reg[4:0]waddr_i=0,raddr_i=0;reg[31:0]data_i=0,excepttype_i=0,current_inst_addr_i=0;reg[5:0]int_i=0;
    wire[31:0]rdo,rco,rcmp,rstt,rcause,repc,rcfg,rprid;
    wire[31:0]ddo,dco,dcmp,dstt,dcause,depc,dcfg,dprid;
    wire rti,dti;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(rdo),.count_o(rco),.compare_o(rcmp),.status_o(rstt),.cause_o(rcause),.epc_o(repc),.config_o(rcfg),.prid_o(rprid),.timer_int_o(rti));
    TopModule d(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(ddo),.count_o(dco),.compare_o(dcmp),.status_o(dstt),.cause_o(dcause),.epc_o(depc),.config_o(dcfg),.prid_o(dprid),.timer_int_o(dti));
    always @(posedge clk or negedge clk)begin
        #1;samples=samples+1;
        if({rdo,rco,rcmp,rstt,rcause,repc,rcfg,rprid,rti}!==({rdo,rco,rcmp,rstt,rcause,repc,rcfg,rprid,rti}^{ddo,dco,dcmp,dstt,dcause,depc,dcfg,dprid,dti}^{rdo,rco,rcmp,rstt,rcause,repc,rcfg,rprid,rti}))errors=errors+1;
    end
    initial begin
        raddr_i=0;repeat(3)@(negedge clk);rst=0;
        for(i=0;i<9;i=i+1)begin @(negedge clk);raddr_i=(i==0)?0:8+i;end
        for(i=0;i<2000;i=i+1)begin
            @(negedge clk);raddr_i=$urandom_range(9,16);we_i=$urandom_range(0,2)==0;waddr_i=$urandom_range(9,14);data_i=$urandom;
            if(waddr_i==13)waddr_i=12;
            current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;excepttype_i=0;int_i=0;
            case($urandom_range(0,15))0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i='ha;3:excepttype_i='hc;4:excepttype_i='hd;5:excepttype_i='he;default:excepttype_i=0;endcase
            if(excepttype_i!=0)we_i=0;
            if(i%71==0)begin we_i=1;waddr_i=11;data_i=rco+3;excepttype_i=0;end
        end
        #2 $finish;
    end
    initial begin #50000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
