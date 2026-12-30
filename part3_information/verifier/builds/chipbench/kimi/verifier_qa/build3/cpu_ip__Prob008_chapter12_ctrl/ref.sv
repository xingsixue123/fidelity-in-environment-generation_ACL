module RefModule(
    input rst,
    input [31:0] excepttype_i, cp0_epc_i,
    input stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem,
    output reg [31:0] new_pc,
    output reg flush,
    output reg [5:0] stall
);
    always @* begin
        new_pc=0; flush=0; stall=0;
        if (!rst) begin
            if (excepttype_i != 0) begin
                flush=1;
                case(excepttype_i)
                    32'h1: new_pc=32'h20;
                    32'h8,32'ha,32'hc,32'hd: new_pc=32'h40;
                    32'he: new_pc=cp0_epc_i;
                    default: new_pc=0;
                endcase
            end else if (stallreq_from_mem) stall=6'b011111;
            else if (stallreq_from_ex) stall=6'b001111;
            else if (stallreq_from_id) stall=6'b000111;
            else if (stallreq_from_if) stall=6'b000111;
        end
    end
endmodule
