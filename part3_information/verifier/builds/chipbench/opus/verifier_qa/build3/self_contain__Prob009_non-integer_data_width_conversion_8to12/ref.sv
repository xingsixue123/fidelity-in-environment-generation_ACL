// Reference: 8-bit to 12-bit converter (3 inputs -> 2 outputs), async active-low reset.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] b1, b2;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 2'd0;
            b1        <= 8'd0;
            b2        <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin b1 <= data_in; cnt <= 2'd1; end
                    2'd1: begin
                        b2 <= data_in; cnt <= 2'd2;
                        valid_out <= 1'b1; data_out <= {b1, data_in[7:4]};
                    end
                    default: begin
                        cnt <= 2'd0;
                        valid_out <= 1'b1; data_out <= {b2[3:0], data_in};
                    end
                endcase
            end
        end
    end
endmodule
