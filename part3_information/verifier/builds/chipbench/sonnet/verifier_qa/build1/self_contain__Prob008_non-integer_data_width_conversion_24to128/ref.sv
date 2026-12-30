// Reference 24-bit -> 128-bit converter.
// sr is a running shift register (5 words = 120 bits) shifted by every valid input; cnt counts valid inputs modulo 16.
// On the 6th, 11th and 16th valid input (cnt = 5, 10, 15) the registered output word is formed:
//   cnt=5 : {sr[119:0], data_in[23:16]}   cnt=10: {sr[111:0], data_in[23:8]}   cnt=15: {sr[103:0], data_in[23:0]}
// valid_out is high for exactly one cycle after such an edge, data_out holds the last word. Async active-low reset.
module RefModule (
    input          clk,
    input          rst_n,
    input          valid_in,
    input  [23:0]  data_in,
    output reg     valid_out,
    output reg [127:0] data_out
);
    reg [3:0]   cnt;
    reg [119:0] sr;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 4'd0;
            sr        <= 120'd0;
            valid_out <= 1'b0;
            data_out  <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                cnt <= cnt + 4'd1;
                sr  <= {sr[95:0], data_in};
                case (cnt)
                    4'd5: begin
                        data_out  <= {sr[119:0], data_in[23:16]};
                        valid_out <= 1'b1;
                    end
                    4'd10: begin
                        data_out  <= {sr[111:0], data_in[23:8]};
                        valid_out <= 1'b1;
                    end
                    4'd15: begin
                        data_out  <= {sr[103:0], data_in[23:0]};
                        valid_out <= 1'b1;
                    end
                    default: ;
                endcase
            end
        end
    end
endmodule
