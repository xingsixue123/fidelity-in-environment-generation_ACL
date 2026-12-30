// Reference: 24-bit -> 128-bit width converter (valid-only handshakes).
// A running shift register takes every valid 24-bit input. On the 6th/11th/16th valid input (counter 5/10/15, modulo 16)
// a 128-bit word is output (registered: valid_out for one cycle, data_out holds): the accumulated bits followed by
// data_in[23:16], data_in[23:8], data_in[23:0] respectively. Async active-low reset clears everything.
module RefModule (
    input          clk,
    input          rst_n,
    input          valid_in,
    input  [23:0]  data_in,
    output reg     valid_out,
    output reg [127:0] data_out
);
    reg [127:0] acc;
    reg [3:0]   cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            acc       <= 128'd0;
            cnt       <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                acc <= {acc[103:0], data_in};
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5:  begin data_out <= {acc[119:0], data_in[23:16]}; valid_out <= 1'b1; end
                    4'd10: begin data_out <= {acc[111:0], data_in[23:8]};  valid_out <= 1'b1; end
                    4'd15: begin data_out <= {acc[103:0], data_in[23:0]};  valid_out <= 1'b1; end
                    default: ;
                endcase
            end
        end
    end
endmodule
