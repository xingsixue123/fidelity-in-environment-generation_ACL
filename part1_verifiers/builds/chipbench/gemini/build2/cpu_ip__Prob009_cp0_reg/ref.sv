module RefModule (
    input         clk,
    input         rst,
    input         we_i,
    input  [4:0]  waddr_i,
    input  [4:0]  raddr_i,
    input  [31:0] data_i,
    input  [31:0] excepttype_i,
    input  [5:0]  int_i,
    input  [31:0] current_inst_addr_i,
    input         is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);

    localparam [4:0] CP0_REG_COUNT   = 5'd9;
    localparam [4:0] CP0_REG_COMPARE = 5'd11;
    localparam [4:0] CP0_REG_STATUS  = 5'd12;
    localparam [4:0] CP0_REG_CAUSE   = 5'd13;
    localparam [4:0] CP0_REG_EPC     = 5'd14;
    localparam [4:0] CP0_REG_PRID    = 5'd15;
    localparam [4:0] CP0_REG_CONFIG  = 5'd16;

    always @(posedge clk) begin
        if (rst == 1'b1) begin
            count_o     <= 32'h0000_0000;
            compare_o   <= 32'h0000_0000;
            status_o    <= 32'h1000_0000;
            cause_o     <= 32'h0000_0000;
            epc_o       <= 32'h0000_0000;
            config_o    <= 32'h0000_8000;
            prid_o      <= 32'h004C_0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;

            if (compare_o != 32'h0000_0000 && count_o == compare_o) begin
                timer_int_o <= 1'b1;
            end

            if (we_i == 1'b1) begin
                case (waddr_i)
                    CP0_REG_COUNT: begin
                        count_o <= data_i;
                    end
                    CP0_REG_COMPARE: begin
                        compare_o   <= data_i;
                        timer_int_o <= 1'b0;
                    end
                    CP0_REG_STATUS: begin
                        status_o <= data_i;
                    end
                    CP0_REG_EPC: begin
                        epc_o <= data_i;
                    end
                    CP0_REG_CAUSE: begin
                        cause_o[9:8] <= data_i[9:8];
                        cause_o[23]  <= data_i[23];
                        cause_o[22]  <= data_i[22];
                    end
                    default: ;
                endcase
            end

            case (excepttype_i)
                32'h0000_0001: begin // external interrupt
                    if (is_in_delayslot_i == 1'b1) begin
                        epc_o       <= current_inst_addr_i - 32'd4;
                        cause_o[31] <= 1'b1;
                    end else begin
                        epc_o       <= current_inst_addr_i;
                        cause_o[31] <= 1'b0;
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'b00000;
                end
                32'h0000_0008: begin // syscall
                    if (status_o[1] == 1'b0) begin
                        if (is_in_delayslot_i == 1'b1) begin
                            epc_o       <= current_inst_addr_i - 32'd4;
                            cause_o[31] <= 1'b1;
                        end else begin
                            epc_o       <= current_inst_addr_i;
                            cause_o[31] <= 1'b0;
                        end
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'b01000;
                end
                32'h0000_000a: begin // invalid instruction
                    if (status_o[1] == 1'b0) begin
                        if (is_in_delayslot_i == 1'b1) begin
                            epc_o       <= current_inst_addr_i - 32'd4;
                            cause_o[31] <= 1'b1;
                        end else begin
                            epc_o       <= current_inst_addr_i;
                            cause_o[31] <= 1'b0;
                        end
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'b01010;
                end
                32'h0000_000d: begin // trap
                    if (status_o[1] == 1'b0) begin
                        if (is_in_delayslot_i == 1'b1) begin
                            epc_o       <= current_inst_addr_i - 32'd4;
                            cause_o[31] <= 1'b1;
                        end else begin
                            epc_o       <= current_inst_addr_i;
                            cause_o[31] <= 1'b0;
                        end
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'b01101;
                end
                32'h0000_000c: begin // overflow
                    if (status_o[1] == 1'b0) begin
                        if (is_in_delayslot_i == 1'b1) begin
                            epc_o       <= current_inst_addr_i - 32'd4;
                            cause_o[31] <= 1'b1;
                        end else begin
                            epc_o       <= current_inst_addr_i;
                            cause_o[31] <= 1'b0;
                        end
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'b01100;
                end
                32'h0000_000e: begin // eret
                    status_o[1] <= 1'b0;
                end
                default: ;
            endcase
        end
    end

    always @(*) begin
        if (rst == 1'b1) begin
            data_o = 32'h0000_0000;
        end else begin
            case (raddr_i)
                CP0_REG_COUNT:   data_o = count_o;
                CP0_REG_COMPARE: data_o = compare_o;
                CP0_REG_STATUS:  data_o = status_o;
                CP0_REG_CAUSE:   data_o = cause_o;
                CP0_REG_EPC:     data_o = epc_o;
                CP0_REG_PRID:    data_o = prid_o;
                CP0_REG_CONFIG:  data_o = config_o;
                default:         data_o = 32'h0000_0000;
            endcase
        end
    end

endmodule
