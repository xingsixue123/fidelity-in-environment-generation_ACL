module RefModule(input clk, rst_n, input logic [7:0] data_in,
    input valid_a, ready_b, output logic ready_a, valid_b, output logic [9:0] data_out);
    logic [9:0] sum;
    logic [1:0] count;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 0; valid_b <= 0; data_out <= 0; sum <= 0; count <= 0;
        end else begin
            if (valid_b && !ready_b) begin ready_a <= 0; end
            else begin ready_a <= 1; if (valid_b) valid_b <= 0; end
            if (ready_a && valid_a) begin
                sum <= (count == 0) ? data_in : sum + data_in;
                data_out <= (count == 0) ? data_in : sum + data_in;
                if (count == 3) begin valid_b <= 1; count <= 0; end
                else count <= count + 1;
            end
        end
    end
endmodule
