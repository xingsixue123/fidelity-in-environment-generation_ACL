module RefModule (
    input          clk,
    input          rst_n,
    input          valid_in,
    input  [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    // 16 inputs (384 bits) make three 128-bit words. A running shift register keeps the previous inputs;
    // the output is formed at the 6th, 11th and 16th valid input (counter 5, 10, 15, modulo 16) and
    // registered: valid_out is high for one cycle after the edge that samples that input.
    reg [3:0]   cnt;
    reg [119:0] sr;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 4'd0;
            sr        <= 120'b0;
            valid_out <= 1'b0;
            data_out  <= 128'b0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                sr  <= {sr[95:0], data_in};
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5:  begin data_out <= {sr[119:0], data_in[23:16]}; valid_out <= 1'b1; end
                    4'd10: begin data_out <= {sr[111:0], data_in[23:8]};  valid_out <= 1'b1; end
                    4'd15: begin data_out <= {sr[103:0], data_in[23:0]};  valid_out <= 1'b1; end
                    default: ;
                endcase
            end
        end
    end
endmodule
