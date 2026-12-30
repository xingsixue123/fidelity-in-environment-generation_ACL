// Reference model: 8-bit to 12-bit converter, groups of three inputs -> two outputs:
// 2nd input: {first, second[7:4]}; 3rd input: {second[3:0], third}. Outputs registered (one cycle after the
// receiving edge), valid_out high for one cycle, data_out holds. Asynchronous active-low reset.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] first, second;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 2'd0; first <= 8'd0; second <= 8'd0; valid_out <= 1'b0; data_out <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin first <= data_in; cnt <= 2'd1; end
                    2'd1: begin second <= data_in; data_out <= {first, data_in[7:4]}; valid_out <= 1'b1; cnt <= 2'd2; end
                    default: begin data_out <= {second[3:0], data_in}; valid_out <= 1'b1; cnt <= 2'd0; end
                endcase
            end
        end
    end
endmodule
