module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic [7:0] data_in,
    input  logic valid_a,
    input  logic ready_b,
    output logic ready_a,
    output logic valid_b,
    output logic [9:0] data_out
);
    int count;
    logic [9:0] sum;
    logic [9:0] pending;
    logic pending_valid;
    always_comb ready_a = !(valid_b && !ready_b);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin valid_b <= 0; data_out <= 0; count <= 0; sum <= 0; pending <= 0; pending_valid <= 0; end
        else begin
            if (valid_b && ready_b) valid_b <= 0;
            else if (pending_valid) begin valid_b <= 1; data_out <= pending; pending_valid <= 0; end
            if (valid_a && ready_a) begin
                if (count == 0) sum <= data_in;
                else sum <= sum + data_in;
                if (count == 3) begin pending <= sum + data_in; pending_valid <= 1; count <= 0; end
                else count <= count + 1;
            end
        end
    end
endmodule
