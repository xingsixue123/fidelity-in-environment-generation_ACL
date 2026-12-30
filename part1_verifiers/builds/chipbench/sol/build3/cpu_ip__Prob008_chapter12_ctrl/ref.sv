module RefModule(rst,excepttype_i,cp0_epc_i,stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem,new_pc,flush,stall);
input wire rst;
input wire [31:0] excepttype_i;
input wire [31:0] cp0_epc_i;
input wire stallreq_from_if;
input wire stallreq_from_id;
input wire stallreq_from_ex;
input wire stallreq_from_mem;
output reg [31:0] new_pc;
output reg flush;
output reg [5:0] stall;
always @* begin new_pc=0;flush=0;stall=0;if(!rst)begin if(excepttype_i!=0)begin flush=1;case(excepttype_i) 1:new_pc=32'h20;8,10,12,13:new_pc=32'h40;14:new_pc=cp0_epc_i;endcase end else if(stallreq_from_mem)stall=6'b011111;else if(stallreq_from_ex)stall=6'b001111;else if(stallreq_from_id||stallreq_from_if)stall=6'b000111;end end
endmodule
