module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic valid_in,
    input  logic [7:0] data_in,
    output logic valid_out,
    output logic [15:0] data_out
);
    int count;
    logic [7:0] first;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin valid_out <= 0; data_out <= 0; count <= 0; first <= 0; end
        else begin
            valid_out <= 0;
            if (valid_in) begin
                if (count == 0) begin first <= data_in; count <= 1; end
                else begin valid_out <= 1; data_out <= {first, data_in}; count <= 0; end
            end
        end
    end
endmodule
