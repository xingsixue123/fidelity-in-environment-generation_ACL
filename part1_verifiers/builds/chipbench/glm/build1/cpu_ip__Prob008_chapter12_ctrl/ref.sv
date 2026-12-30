module RefModule(
    input  logic rst,
    input  logic [31:0] excepttype_i,
    input  logic [31:0] cp0_epc_i,
    input  logic stallreq_from_if,
    input  logic stallreq_from_id,
    input  logic stallreq_from_ex,
    input  logic stallreq_from_mem,
    output logic [31:0] new_pc,
    output logic flush,
    output logic [5:0] stall
);
    always_comb begin
        if (rst) begin
            stall = 6'b000000; flush = 0; new_pc = 0;
        end else if (excepttype_i != 0) begin
            flush = 1; stall = 6'b000000;
            case (excepttype_i)
                32'h00000001: new_pc = 32'h00000020;
                32'h0000000e: new_pc = cp0_epc_i;
                default: new_pc = 32'h00000040;
            endcase
        end else if (stallreq_from_mem) begin stall = 6'b011111; flush = 0; new_pc = 0; end
        else if (stallreq_from_ex) begin stall = 6'b001111; flush = 0; new_pc = 0; end
        else if (stallreq_from_id) begin stall = 6'b000111; flush = 0; new_pc = 0; end
        else if (stallreq_from_if) begin stall = 6'b000111; flush = 0; new_pc = 0; end
        else begin stall = 6'b000000; flush = 0; new_pc = 0; end
    end
endmodule
