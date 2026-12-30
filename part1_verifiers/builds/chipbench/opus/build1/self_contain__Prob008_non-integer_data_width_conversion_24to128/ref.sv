// Reference: 24 -> 128 bit width conversion. 120-bit shift register of the last 5 inputs; a 4-bit
// counter of valid inputs (mod 16). On the 6th/11th/16th valid input (counter 5/10/15) the
// registered output is {acc[119:0],din[23:16]} / {acc[111:0],din[23:8]} / {acc[103:0],din}.
// valid_out high for one cycle after that edge; data_out holds. Asynchronous active-low reset.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [3:0]   cnt;
    reg [119:0] acc;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 4'd0; acc <= 120'd0; valid_out <= 1'b0; data_out <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                cnt <= cnt + 4'd1;
                acc <= {acc[95:0], data_in};
                case (cnt)
                    4'd5:  begin valid_out <= 1'b1; data_out <= {acc[119:0], data_in[23:16]}; end
                    4'd10: begin valid_out <= 1'b1; data_out <= {acc[111:0], data_in[23:8]};  end
                    4'd15: begin valid_out <= 1'b1; data_out <= {acc[103:0], data_in};        end
                    default: ;
                endcase
            end
        end
    end
endmodule
