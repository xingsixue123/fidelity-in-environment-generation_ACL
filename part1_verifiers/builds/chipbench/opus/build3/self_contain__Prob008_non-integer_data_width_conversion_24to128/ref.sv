// Reference model: 24-bit -> 128-bit width conversion (16 inputs -> 3 outputs).
// A 120-bit shift register takes every valid input; the input counter counts valid inputs mod 16.
// At the 6th/11th/16th valid input (count 5/10/15) the registered output is
//   {lock[119:0], data_in[23:16]}, {lock[111:0], data_in[23:8]}, {lock[103:0], data_in[23:0]}
// with valid_out high for one cycle; data_out holds otherwise. Async active-low reset.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [3:0]   cnt;
    reg [119:0] lock;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 4'd0; lock <= 120'd0; valid_out <= 1'b0; data_out <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                cnt  <= cnt + 4'd1;
                lock <= {lock[95:0], data_in};
                case (cnt)
                    4'd5:  begin valid_out <= 1'b1; data_out <= {lock[119:0], data_in[23:16]}; end
                    4'd10: begin valid_out <= 1'b1; data_out <= {lock[111:0], data_in[23:8]};  end
                    4'd15: begin valid_out <= 1'b1; data_out <= {lock[103:0], data_in};        end
                    default: ;
                endcase
            end
        end
    end
endmodule
