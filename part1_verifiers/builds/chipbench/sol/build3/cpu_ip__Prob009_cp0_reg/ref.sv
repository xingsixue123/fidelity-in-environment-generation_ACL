module RefModule(clk,rst,we_i,waddr_i,raddr_i,data_i,excepttype_i,int_i,current_inst_addr_i,is_in_delayslot_i,data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,timer_int_o);
input wire clk;
input wire rst;
input wire we_i;
input wire [4:0] waddr_i;
input wire [4:0] raddr_i;
input wire [31:0] data_i;
input wire [31:0] excepttype_i;
input wire [5:0] int_i;
input wire [31:0] current_inst_addr_i;
input wire is_in_delayslot_i;
output reg [31:0] data_o;
output reg [31:0] count_o;
output reg [31:0] compare_o;
output reg [31:0] status_o;
output reg [31:0] cause_o;
output reg [31:0] epc_o;
output reg [31:0] config_o;
output reg [31:0] prid_o;
output reg timer_int_o;
always @* begin data_o=0;if(!rst)case(raddr_i) 9:data_o=count_o;11:data_o=compare_o;12:data_o=status_o;13:data_o=cause_o;14:data_o=epc_o;15:data_o=prid_o;16:data_o=config_o;endcase end always @(posedge clk) begin if(rst)begin count_o<=0;compare_o<=0;status_o<=32'h10000000;cause_o<=0;epc_o<=0;config_o<=32'h00008000;prid_o<=32'h004c0102;timer_int_o<=0;end else begin count_o<=count_o+1;cause_o[15:10]<=int_i;if(compare_o!=0&&count_o==compare_o)timer_int_o<=1;if(we_i)case(waddr_i) 9:count_o<=data_i;11:begin compare_o<=data_i;timer_int_o<=0;end 12:status_o<=data_i;13:begin cause_o[9:8]<=data_i[9:8];cause_o[23:22]<=data_i[23:22];end 14:epc_o<=data_i;endcase case(excepttype_i) 1,8,10,12,13:begin if(excepttype_i==1||!status_o[1])begin cause_o[31]<=is_in_delayslot_i;epc_o<=current_inst_addr_i-(is_in_delayslot_i?4:0);end status_o[1]<=1;case(excepttype_i) 1:cause_o[6:2]<=0;8:cause_o[6:2]<=8;10:cause_o[6:2]<=10;12:cause_o[6:2]<=12;13:cause_o[6:2]<=13;endcase end 14:status_o[1]<=0;endcase end end
endmodule
