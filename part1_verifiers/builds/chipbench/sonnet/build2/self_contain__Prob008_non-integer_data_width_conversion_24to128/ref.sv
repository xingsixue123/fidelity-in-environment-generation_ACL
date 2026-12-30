// Reference model: 24-bit -> 128-bit data width conversion (valid-only handshakes, async active-low reset).
// A running 128-bit shift register takes every valid 24-bit input (first input ends up in the highest position).
// A word is produced on the 6th, 11th and 16th valid input of each 16-input cycle (counter 5, 10, 15),
// registered: it appears after the edge that samples that input.
module RefModule (
    input          clk,
    input          rst_n,
    input          valid_in,
    input  [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [3:0]   cnt;      // number of valid inputs received, modulo 16
    reg [127:0] acc;      // running shift register of the previous inputs

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            cnt       <= 4'd0;
            acc       <= 128'd0;
        end else begin
            valid_out <= 1'b0;                          // one-cycle pulse, registered
            if (valid_in) begin
                acc <= {acc[103:0], data_in};
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5: begin                          // 5 inputs (120 bits) + top 8 bits of this input
                        data_out  <= {acc[119:0], data_in[23:16]};
                        valid_out <= 1'b1;
                    end
                    4'd10: begin                         // 16 leftover bits + 4 inputs (96) + top 16 bits of this input
                        data_out  <= {acc[111:0], data_in[23:8]};
                        valid_out <= 1'b1;
                    end
                    4'd15: begin                         // 8 leftover bits + 4 inputs (96) + this whole input
                        data_out  <= {acc[103:0], data_in[23:0]};
                        valid_out <= 1'b1;
                    end
                    default: ;
                endcase
            end
        end
    end
endmodule
