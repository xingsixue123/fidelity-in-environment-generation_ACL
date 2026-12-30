module RefModule(output logic readM,output logic [15:0] address,inout wire [15:0] data,input inputReady,input reset_n,input clk,output logic [15:0] num_inst,output logic [15:0] output_port);
  localparam START=0,FETCH=1,EXEC=2;
  logic [1:0] state;
  logic [15:0] pc,instruction;
  logic [15:0] regs[0:3];
  logic [3:0] opcode; logic [1:0] rs,rt,rd; logic [5:0] func; logic [7:0] imm;
  logic [15:0] alu_result,write_data,next_pc; logic write_reg; logic [1:0] write_addr;
  assign {opcode,rs,rt,rd,imm,func}=instruction;
  always @(posedge clk or negedge reset_n) begin
    if(!reset_n) begin
      state<=START; pc<=0; num_inst<=0; readM<=0; address<=0; output_port<=16'bz;
      regs[0]<=0; regs[1]<=0; regs[2]<=0; regs[3]<=0;
    end else case(state)
      START: begin readM<=1; address<=pc; state<=FETCH; end
      FETCH: begin
        if(inputReady) begin
          instruction<=data; state<=EXEC; readM<=0; address<=pc;
          output_port <= ((instruction[15:12]==4'd15) && (instruction[5:0]==6'd28)) ? regs[instruction[11:10]] : 16'bz;
        end else begin readM<=1; address<=pc; end
      end
      EXEC: begin
        write_reg=0; write_addr=rd; write_data=alu_result; next_pc=pc+1;
        case(opcode)
          4'd4: begin write_reg=1; write_addr=rt; alu_result=regs[rs]+$signed({{8{imm[7]}},imm}); end
          4'd5: begin write_reg=1; write_addr=rt; alu_result=regs[rs]|{8'b0,imm}; end
          4'd6: begin write_reg=1; write_addr=rt; alu_result={imm,8'b0}; end
          4'd9: next_pc={pc[15:12],instruction[11:0]};
          4'd1: if(regs[rs]==regs[rt]) next_pc=pc+$signed({{8{imm[7]}},imm});
          4'd15: begin
            write_addr=rd;
            case(func)
              6'd0: begin alu_result=regs[rs]+regs[rt]; write_reg=1; end
              6'd1: begin alu_result=regs[rs]-regs[rt]; write_reg=1; end
              6'd3: begin alu_result=regs[rs]|regs[rt]; write_reg=1; end
              default: write_reg=0;
            endcase
          end
          default: write_reg=0;
        endcase
        if(write_reg) regs[write_addr]<=write_data;
        pc<=next_pc; num_inst<=num_inst+1;
        readM<=1; address<=next_pc; state<=FETCH; output_port<=16'bz;
      end
      default: state<=START;
    endcase
  end
endmodule
