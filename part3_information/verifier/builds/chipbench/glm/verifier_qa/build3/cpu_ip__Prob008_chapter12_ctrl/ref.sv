module RefModule(input rst, input logic [31:0] excepttype_i, cp0_epc_i,
    input stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem,
    output logic [31:0] new_pc, output logic flush, output logic [5:0] stall);
    always_comb begin
        if (rst) begin
            stall=0; flush=0; new_pc=0;
        end else if (excepttype_i != 0) begin
            stall=0; flush=1;
            case (excepttype_i)
                32'h1: new_pc=32'h20;
                32'h8,32'ha,32'hc,32'hd: new_pc=32'h40;
                32'he: new_pc=cp0_epc_i;
                default: new_pc=0;
            endcase
        end else if (stallreq_from_mem) begin stall=6'b011111; flush=0; new_pc=0; end
        else if (stallreq_from_ex) begin stall=6'b001111; flush=0; new_pc=0; end
        else if (stallreq_from_id || stallreq_from_if) begin stall=6'b000111; flush=0; new_pc=0; end
        else begin stall=0; flush=0; new_pc=0; end
    end
endmodule
