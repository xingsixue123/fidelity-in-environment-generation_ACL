module RefModule(input clk, rst_n, valid_in, input logic [7:0] data_in,
    output reg valid_out, output reg [15:0] data_out);
    logic [7:0] first;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin valid_out <= 0; data_out <= 0; first <= 0; end
        else begin
            if (valid_out) valid_out <= 0;
            if (valid_in) begin
                if (first_pending) begin data_out <= {first,data_in}; valid_out <= 1; end
                else first <= data_in;
            end
        end
    end
    logic first_pending;
    always_ff @(posedge clk or negedge rst_n) if (!rst_n) first_pending <= 0; else if (valid_in) first_pending <= !first_pending;
endmodule
