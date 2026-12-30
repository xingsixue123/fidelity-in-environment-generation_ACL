module RefModule(input clk,input rst,input we_i,input [4:0] waddr_i,input [4:0] raddr_i,input [31:0] data_i,input [31:0] excepttype_i,input [5:0] int_i,input [31:0] current_inst_addr_i,input is_in_delayslot_i,
output logic [31:0] data_o,output logic [31:0] count_o,output logic [31:0] compare_o,output logic [31:0] status_o,output logic [31:0] cause_o,output logic [31:0] epc_o,output logic [31:0] config_o,output logic [31:0] prid_o,output logic timer_int_o);
  always @(posedge clk or posedge rst) begin
    if(rst) begin
      count_o<=0;compare_o<=0;status_o<=32'h10000000;cause_o<=0;epc_o<=0;config_o<=32'h00008000;prid_o<=32'h004C0102;timer_int_o<=0;
    end else begin
      if(we_i && waddr_i==5'd9) count_o<=data_i; else count_o<=count_o+1;
      if(we_i && waddr_i==5'd11) begin compare_o<=data_i; timer_int_o<=0; end
      else if(compare_o!=0 && count_o==compare_o) timer_int_o<=1;
      if(we_i && waddr_i==5'd12) status_o<=data_i;
      if(we_i && waddr_i==5'd13) begin cause_o[9:8]<=data_i[9:8]; cause_o[22]<=data_i[22]; cause_o[23]<=data_i[23]; end
      if(we_i && waddr_i==5'd14) epc_o<=data_i;
      if(excepttype_i==32'he) status_o[1]<=0;
      else if(excepttype_i==32'h1 || excepttype_i==32'h8 || excepttype_i==32'ha || excepttype_i==32'hc || excepttype_i==32'hd) begin
        status_o[1]<=1;
        case(excepttype_i)
          32'h1: cause_o[6:2]<=0;
          32'h8: cause_o[6:2]<=5'd8;
          32'ha: cause_o[6:2]<=5'd10;
          32'hc: cause_o[6:2]<=5'd12;
          default: cause_o[6:2]<=5'd13;
        endcase
        if(excepttype_i==32'h1 || !status_o[1]) begin
          cause_o[31]<=is_in_delayslot_i;
          epc_o<=is_in_delayslot_i ? (current_inst_addr_i-4):current_inst_addr_i;
        end
      end
      cause_o[15:10]<=int_i;
    end
  end
  always @(*) begin
    case(raddr_i)
      5'd9: data_o=count_o;
      5'd11: data_o=compare_o;
      5'd12: data_o=status_o;
      5'd13: data_o=cause_o;
      5'd14: data_o=epc_o;
      5'd15: data_o=prid_o;
      5'd16: data_o=config_o;
      default: data_o=0;
    endcase
    if(rst) data_o=0;
  end
endmodule
