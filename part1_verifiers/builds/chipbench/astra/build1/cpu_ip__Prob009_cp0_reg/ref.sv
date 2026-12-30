// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst,
    input wire we_i,
    input wire [5-1:0] waddr_i,
    input wire [5-1:0] raddr_i,
    input wire [32-1:0] data_i,
    input wire [32-1:0] excepttype_i,
    input wire [6-1:0] int_i,
    input wire [32-1:0] current_inst_addr_i,
    input wire is_in_delayslot_i,
    output logic [32-1:0] data_o,
    output logic [32-1:0] count_o,
    output logic [32-1:0] compare_o,
    output logic [32-1:0] status_o,
    output logic [32-1:0] cause_o,
    output logic [32-1:0] epc_o,
    output logic [32-1:0] config_o,
    output logic [32-1:0] prid_o,
    output logic timer_int_o
);
always @* begin
 data_o=0;
 if(!rst) case(raddr_i)
 9:data_o=count_o; 11:data_o=compare_o; 12:data_o=status_o;
 13:data_o=cause_o; 14:data_o=epc_o; 15:data_o=prid_o; 16:data_o=config_o;
 endcase
end
always @(posedge clk) begin
 if(rst) begin
  count_o<=0; compare_o<=0; status_o<=32'h10000000; cause_o<=0;
  epc_o<=0; config_o<=32'h00008000; prid_o<=32'h004c0102; timer_int_o<=0;
 end else begin
  count_o<=count_o+1'b1; cause_o[15:10]<=int_i;
  if(compare_o!=0 && count_o==compare_o) timer_int_o<=1;
  if(we_i) case(waddr_i)
   9:count_o<=data_i;
   11:begin compare_o<=data_i; timer_int_o<=0; end
   12:status_o<=data_i;
   13:begin cause_o[9:8]<=data_i[9:8]; cause_o[23]<=data_i[23]; cause_o[22]<=data_i[22]; end
   14:epc_o<=data_i;
  endcase
  case(excepttype_i)
   1,8,10,12,13:begin
    status_o[1]<=1;
    cause_o[6:2]<=(excepttype_i==1)?5'd0:excepttype_i[4:0];
    if(excepttype_i==1 || !status_o[1]) begin
     epc_o<=is_in_delayslot_i?(current_inst_addr_i-32'd4):current_inst_addr_i;
     cause_o[31]<=is_in_delayslot_i;
    end
   end
   14:status_o[1]<=0;
  endcase
 end
end
endmodule
