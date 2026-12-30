// Reference model: 24-bit stream -> 128-bit words (16 inputs = 3 outputs, 128-bit boundaries cut through 24-bit words).
// A running shift register of whole 24-bit inputs; outputs registered on the 6th/11th/16th valid input.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [127:0] shreg;     // previous whole inputs, newest in the low 24 bits
    reg [3:0]   cnt;       // valid inputs received so far, modulo 16

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            shreg     <= 128'd0;
            cnt       <= 4'd0;
            valid_out <= 1'b0;
            data_out  <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                shreg <= {shreg[103:0], data_in};
                cnt   <= cnt + 4'd1;
                if (cnt == 4'd5) begin
                    data_out  <= {shreg[119:0], data_in[23:16]};
                    valid_out <= 1'b1;
                end else if (cnt == 4'd10) begin
                    data_out  <= {shreg[111:0], data_in[23:8]};
                    valid_out <= 1'b1;
                end else if (cnt == 4'd15) begin
                    data_out  <= {shreg[103:0], data_in[23:0]};
                    valid_out <= 1'b1;
                end
            end
        end
    end
endmodule
