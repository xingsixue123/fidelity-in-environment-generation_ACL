// Reference: 8-bit to 12-bit conversion in groups of 3 inputs -> 2 outputs (registered, valid_out
// one cycle per output, data_out holds). Async active-low reset restarts the group.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] prev;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 2'd0;
            prev      <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                prev <= data_in;
                case (cnt)
                    2'd0: cnt <= 2'd1;
                    2'd1: begin cnt <= 2'd2; valid_out <= 1'b1; data_out <= {prev, data_in[7:4]}; end
                    default: begin cnt <= 2'd0; valid_out <= 1'b1; data_out <= {prev[3:0], data_in}; end
                endcase
            end
        end
    end
endmodule
