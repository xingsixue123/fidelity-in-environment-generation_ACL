module RefModule(input rst,input [31:0] excepttype_i,input [31:0] cp0_epc_i,input stallreq_from_if,input stallreq_from_id,input stallreq_from_ex,input stallreq_from_mem,output logic [31:0] new_pc,output logic flush,output logic [5:0] stall);
  always @(*) begin
    new_pc=0; flush=0; stall=0;
    if(rst) begin new_pc=0; flush=0; stall=0; end
    else case(excepttype_i)
      32'h1: begin flush=1; new_pc=32'h20; end
      32'h8,32'ha,32'hc,32'hd: begin flush=1; new_pc=32'h40; end
      32'he: begin flush=1; new_pc=cp0_epc_i; end
      default: begin
        if(stallreq_from_mem) stall=6'b011111;
        else if(stallreq_from_ex) stall=6'b001111;
        else if(stallreq_from_id) stall=6'b000111;
        else if(stallreq_from_if) stall=6'b000111;
      end
    endcase
  end
endmodule
