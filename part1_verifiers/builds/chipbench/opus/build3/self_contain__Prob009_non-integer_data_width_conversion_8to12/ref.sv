// Reference model: 8-bit -> 12-bit conversion in groups of three inputs.
// 2nd input of a group: data_out <= {first, second[7:4]}; 3rd: data_out <= {second[3:0], third};
// valid_out high for one cycle after each such edge; data_out holds otherwise.
// Async active-low reset: valid_out = data_out = 0, the group restarts.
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
            cnt <= 2'd0; prev <= 8'd0; valid_out <= 1'b0; data_out <= 12'd0;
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
