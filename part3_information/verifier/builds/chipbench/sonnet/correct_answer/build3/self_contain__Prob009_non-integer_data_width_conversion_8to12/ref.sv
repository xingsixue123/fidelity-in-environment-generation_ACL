// Reference model: 8-bit -> 12-bit width converter (groups of three inputs -> two 12-bit outputs),
// valid-only handshake, registered outputs, active-low asynchronous reset.
//   input #1 of a group : stored
//   input #2            : out = {in1, in2[7:4]}   (valid_out high in the next cycle)
//   input #3            : out = {in2[3:0], in3}   (valid_out high in the next cycle)
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] idx;          // number of inputs already received in the current group (0,1,2)
    reg [7:0] in1, in2;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            idx       <= 2'd0;
            in1       <= 8'd0;
            in2       <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (idx == 2'd0) begin
                    in1 <= data_in;
                    idx <= 2'd1;
                end else if (idx == 2'd1) begin
                    in2       <= data_in;
                    data_out  <= {in1, data_in[7:4]};
                    valid_out <= 1'b1;
                    idx       <= 2'd2;
                end else begin
                    data_out  <= {in2[3:0], data_in};
                    valid_out <= 1'b1;
                    idx       <= 2'd0;
                end
            end
        end
    end
endmodule
