module RefModule(input clk,rst,we_i,input[4:0]waddr_i,raddr_i,input[31:0]data_i,
 input[31:0]excepttype_i,input[5:0]int_i,input[31:0]current_inst_addr_i,input is_in_delayslot_i,
 output reg[31:0]data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,output reg timer_int_o);
always @(posedge clk)begin
 if(rst)begin count_o<=0;compare_o<=0;status_o<=32'h10000000;cause_o<=0;epc_o<=0;
  config_o<=32'h00008000;prid_o<=32'h004c0102;timer_int_o<=0;end
 else begin
  count_o<=count_o+1;cause_o[15:10]<=int_i;
  if(compare_o!=0&&count_o==compare_o)timer_int_o<=1;
  if(we_i)case(waddr_i)
   9:count_o<=data_i;11:begin compare_o<=data_i;timer_int_o<=0;end
   12:status_o<=data_i;14:epc_o<=data_i;
   13:begin cause_o[9:8]<=data_i[9:8];cause_o[23]<=data_i[23];cause_o[22]<=data_i[22];end
  endcase
  case(excepttype_i)
   1:begin if(is_in_delayslot_i)begin epc_o<=current_inst_addr_i-4;cause_o[31]<=1;end
    else begin epc_o<=current_inst_addr_i;cause_o[31]<=0;end status_o[1]<=1;cause_o[6:2]<=0;end
   8,10,12,13:begin
    if(!status_o[1])begin if(is_in_delayslot_i)begin
     if(excepttype_i==12)epc_o<=current_inst_addr_i-4;else epc_o<=current_inst_addr_i-4;
     cause_o[31]<=1;end else begin epc_o<=current_inst_addr_i;cause_o[31]<=0;end end
    status_o[1]<=1;case(excepttype_i)8:cause_o[6:2]<=8;10:cause_o[6:2]<=10;12:cause_o[6:2]<=12;13:cause_o[6:2]<=13;endcase end
   14:status_o[1]<=0;default:;
  endcase
 end
end
always @*begin
 if(rst)data_o=0;else case(raddr_i)9:data_o=count_o;11:data_o=compare_o;12:data_o=status_o;
  13:data_o=cause_o;14:data_o=epc_o;15:data_o=prid_o;16:data_o=config_o;default:data_o=0;endcase
end
endmodule
