module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic valid_in,
    input  logic [23:0] data_in,
    output logic valid_out,
    output logic [127:0] data_out
);
    int count;
    logic [127:0] accum;
    logic [23:0] cur;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin valid_out <= 0; data_out <= 0; count <= 0; accum <= 0; cur <= 0; end
        else begin
            valid_out <= 0;
            if (valid_in) begin
                cur <= data_in;
                accum <= {accum[103:0], data_in};
                if (count == 15) begin valid_out <= 1; data_out <= {accum[103:0], data_in}; count <= 0; end
                else count <= count + 1;
            end
        end
    end
endmodule
